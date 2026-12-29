"""Lightweight, additive schema migration.

`Base.metadata.create_all()` only creates *missing tables*; it never adds new
columns to tables that already exist. When the model files evolve (e.g. the
`courses` table gained Academy columns, `users` gained `is_approved`) a database
that was created earlier on the server keeps the OLD table layout, so every
SELECT/INSERT that touches the new columns fails with "no such column" (HTTP 500
-> "Failed to fetch"), while a freshly created local database works fine.

`ensure_schema()` compares the live database with the SQLAlchemy models and runs
`ALTER TABLE ... ADD COLUMN` for anything missing. It never drops or rewrites data.
"""
import logging
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

logger = logging.getLogger("edutrack.migrate")

# Values written to rows that already exist when a column is added.
# (Column default only applies to new rows created through the ORM.)
BACKFILL = {
    ("users", "is_approved"): "1",   # existing accounts stay usable
}


def _default_sql(column, dialect_name: str):
    """Return a literal DEFAULT clause for simple scalar python defaults."""
    default = column.default
    if default is None or not getattr(default, "is_scalar", False):
        return None
    value = default.arg
    if isinstance(value, bool):
        if dialect_name == "sqlite":
            return "DEFAULT 1" if value else "DEFAULT 0"
        return "DEFAULT TRUE" if value else "DEFAULT FALSE"
    if isinstance(value, (int, float)):
        return f"DEFAULT {value}"
    if isinstance(value, str):
        return "DEFAULT '" + value.replace("'", "''") + "'"
    return None


def deduplicate_and_trim_all(engine: Engine) -> dict:
    """Trim all entity names and merge duplicate records so the hierarchy stays clean."""
    from collections import defaultdict
    cleaned = {"states": 0, "types": 0, "districts": 0, "institutions": 0}
    with engine.begin() as conn:
        # 1. States
        states = conn.execute(text("SELECT id, name FROM states")).fetchall()
        groups = defaultdict(list)
        for s_id, s_name in states:
            groups[(s_name or "").strip().lower()].append((s_id, s_name))
        for norm, items in groups.items():
            if not norm:
                continue
            items.sort(key=lambda x: (0 if x[1] == x[1].strip() else 1, x[0]))
            primary_id, primary_name = items[0]
            for dup_id, _ in items[1:]:
                conn.execute(text("UPDATE districts SET state_id = :pri WHERE state_id = :dup"), {"pri": primary_id, "dup": dup_id})
                conn.execute(text("DELETE FROM states WHERE id = :dup"), {"dup": dup_id})
                cleaned["states"] += 1
            conn.execute(text("UPDATE states SET name = :n WHERE id = :id"), {"n": primary_name.strip(), "id": primary_id})

        # 2. Institution Types
        types = conn.execute(text("SELECT id, name FROM institution_types")).fetchall()
        groups = defaultdict(list)
        for t_id, t_name in types:
            groups[(t_name or "").strip().lower()].append((t_id, t_name))
        for norm, items in groups.items():
            if not norm:
                continue
            items.sort(key=lambda x: (0 if x[1] == x[1].strip() else 1, x[0]))
            primary_id, primary_name = items[0]
            for dup_id, _ in items[1:]:
                conn.execute(text("UPDATE institutions SET institution_type_id = :pri WHERE institution_type_id = :dup"), {"pri": primary_id, "dup": dup_id})
                conn.execute(text("DELETE FROM institution_types WHERE id = :dup"), {"dup": dup_id})
                cleaned["types"] += 1
            conn.execute(text("UPDATE institution_types SET name = :n WHERE id = :id"), {"n": primary_name.strip(), "id": primary_id})

        # 3. Districts
        districts = conn.execute(text("SELECT id, name, state_id FROM districts")).fetchall()
        groups = defaultdict(list)
        for d_id, d_name, s_id in districts:
            groups[(s_id, (d_name or "").strip().lower())].append((d_id, d_name))
        for _, items in groups.items():
            items.sort(key=lambda x: (0 if x[1] == x[1].strip() else 1, x[0]))
            primary_id, primary_name = items[0]
            for dup_id, _ in items[1:]:
                conn.execute(text("UPDATE institutions SET district_id = :pri WHERE district_id = :dup"), {"pri": primary_id, "dup": dup_id})
                conn.execute(text("DELETE FROM districts WHERE id = :dup"), {"dup": dup_id})
                cleaned["districts"] += 1
            conn.execute(text("UPDATE districts SET name = :n WHERE id = :id"), {"n": primary_name.strip(), "id": primary_id})

        # 4. Institutions (keep distinct institution_type_id separate)
        insts = conn.execute(text("SELECT id, name, district_id, institution_type_id FROM institutions")).fetchall()
        groups = defaultdict(list)
        for i_id, i_name, d_id, t_id in insts:
            groups[(d_id, t_id, (i_name or "").strip().lower())].append((i_id, i_name))
        for _, items in groups.items():
            items.sort(key=lambda x: (0 if x[1] == x[1].strip() else 1, x[0]))
            primary_id, primary_name = items[0]
            for dup_id, _ in items[1:]:
                conn.execute(text("UPDATE courses SET institution_id = :pri WHERE institution_id = :dup"), {"pri": primary_id, "dup": dup_id})
                conn.execute(text("UPDATE institution_programs SET institution_id = :pri WHERE institution_id = :dup"), {"pri": primary_id, "dup": dup_id})
                conn.execute(text("UPDATE events SET institution_id = :pri WHERE institution_id = :dup"), {"pri": primary_id, "dup": dup_id})
                conn.execute(text("DELETE FROM institutions WHERE id = :dup"), {"dup": dup_id})
                cleaned["institutions"] += 1
            conn.execute(text("UPDATE institutions SET name = :n WHERE id = :id"), {"n": primary_name.strip(), "id": primary_id})

        # 5. Trim courses & branches
        conn.execute(text("UPDATE courses SET name = TRIM(name) WHERE name IS NOT NULL AND name != TRIM(name)"))
        conn.execute(text("UPDATE branches SET name = TRIM(name) WHERE name IS NOT NULL AND name != TRIM(name)"))

    return cleaned


def ensure_schema(engine: Engine, metadata) -> None:
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    dialect = engine.dialect.name

    for table in metadata.sorted_tables:
        if table.name not in existing_tables:
            continue  # create_all() handles brand-new tables
        existing_cols = {c["name"] for c in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name in existing_cols:
                continue
            col_type = column.type.compile(dialect=engine.dialect)
            parts = [f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {col_type}']
            default_sql = _default_sql(column, dialect)
            if default_sql:
                parts.append(default_sql)
            # SQLite/Postgres both accept an inline reference on a new nullable column.
            for fk in column.foreign_keys:
                ref = f'REFERENCES "{fk.column.table.name}" ("{fk.column.name}")'
                parts.append(ref + (f" ON DELETE {fk.ondelete}" if fk.ondelete else ""))
            # NOT NULL cannot be added without a default on existing rows; keep nullable.
            statement = " ".join(parts)
            try:
                with engine.begin() as conn:
                    conn.execute(text(statement))
                    backfill = BACKFILL.get((table.name, column.name))
                    if backfill is not None:
                        conn.execute(text(f'UPDATE "{table.name}" SET "{column.name}" = {backfill}'))
                logger.warning("Schema migration applied: %s", statement)
            except Exception as exc:  # never block startup because of a migration problem
                logger.error("Schema migration FAILED for %s.%s: %s", table.name, column.name, exc)

    import os
    if os.getenv("RUN_STARTUP_DEDUP", "false").lower() in ("true", "1", "yes"):
        try:
            dedup_stats = deduplicate_and_trim_all(engine)
            total = sum(dedup_stats.values())
            if total > 0:
                logger.warning("Cleaned up and deduplicated %d entity records: %s", total, dedup_stats)
        except Exception as exc:
            logger.error("Data deduplication failed: %s", exc)

    # Ensure performance indexes exist on foreign keys
    indexes = [
        ("idx_institutions_district_id", "institutions", "district_id"),
        ("idx_institutions_type_id", "institutions", "institution_type_id"),
        ("idx_institutions_aishe_code", "institutions", "aishe_code"),
        ("idx_institutions_aicte_id", "institutions", "aicte_id"),
        ("idx_institutions_aicte_perm_id", "institutions", "aicte_permanent_id"),
        ("idx_inst_programs_inst_year", "institution_programs", "institution_id"),
        ("idx_inst_programs_level", "institution_programs", "program_level"),
        ("idx_courses_institution_id", "courses", "institution_id"),
        ("idx_branches_course_id", "branches", "course_id"),
        ("idx_academic_years_branch_id", "academic_years", "branch_id"),
        ("idx_districts_state_id", "districts", "state_id"),
        ("idx_syllabus_entries_ay_id", "syllabus_entries", "academic_year_id"),
        ("ix_institutions_city_id", "institutions", "city_id"),
        ("ix_institution_programs_institution_course_id", "institution_programs", "institution_course_id"),
        ("ix_courses_institution_course_id", "courses", "institution_course_id"),
        ("ix_academic_years_session_id", "academic_years", "session_id"),
    ]
    with engine.begin() as conn:
        for idx_name, table_name, col_name in indexes:
            try:
                conn.execute(text(f'CREATE INDEX IF NOT EXISTS "{idx_name}" ON "{table_name}" ("{col_name}")'))
            except Exception as e:
                logger.debug("Index creation %s skipped: %s", idx_name, e)
