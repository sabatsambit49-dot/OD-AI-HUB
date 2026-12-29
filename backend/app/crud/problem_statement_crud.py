from datetime import date
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, or_

from app.models.problem_statement import ProblemStatement, ProblemStatementAttachment
from app.schemas.problem_statement import ProblemStatementCreate, ProblemStatementUpdate


def _apply_filters(
    query,
    category: Optional[str] = None,
    difficulty: Optional[str] = None,
    state_name: Optional[str] = None,
    department: Optional[str] = None,
    search: Optional[str] = None,
    has_pdf: Optional[bool] = None,
    has_text: Optional[bool] = None,
):
    if category:
        query = query.filter(func.lower(func.trim(ProblemStatement.category)) == category.strip().lower())
    if difficulty:
        query = query.filter(func.lower(func.trim(ProblemStatement.difficulty)) == difficulty.strip().lower())
    if state_name:
        query = query.filter(func.lower(func.trim(ProblemStatement.state_name)) == state_name.strip().lower())
    if department:
        query = query.filter(func.lower(func.trim(ProblemStatement.department)) == department.strip().lower())
    if search and search.strip():
        search_term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                ProblemStatement.title.ilike(search_term),
                ProblemStatement.description.ilike(search_term),
                ProblemStatement.organization.ilike(search_term),
                ProblemStatement.department.ilike(search_term),
                ProblemStatement.state_name.ilike(search_term),
                ProblemStatement.district_name.ilike(search_term),
                ProblemStatement.city.ilike(search_term),
                ProblemStatement.additional_info.ilike(search_term),
                ProblemStatement.attachments.any(ProblemStatementAttachment.filename.ilike(search_term)),
            )
        )
    if has_pdf is True:
        query = query.filter(
            or_(
                (ProblemStatement.file_url.isnot(None) & (ProblemStatement.file_url != "")),
                ProblemStatement.attachments.any(),
            )
        )
    if has_text is True:
        query = query.filter(ProblemStatement.description.isnot(None), ProblemStatement.description != "")
    return query


def get_problem_statement(db: Session, id: int) -> Optional[ProblemStatement]:
    return (
        db.query(ProblemStatement)
        .options(joinedload(ProblemStatement.attachments))
        .filter(ProblemStatement.id == id)
        .first()
    )


def get_problem_statements(
    db: Session,
    category: Optional[str] = None,
    difficulty: Optional[str] = None,
    state_name: Optional[str] = None,
    department: Optional[str] = None,
    search: Optional[str] = None,
    has_pdf: Optional[bool] = None,
    has_text: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[ProblemStatement]:
    query = db.query(ProblemStatement).options(joinedload(ProblemStatement.attachments))
    query = _apply_filters(
        query,
        category=category,
        difficulty=difficulty,
        state_name=state_name,
        department=department,
        search=search,
        has_pdf=has_pdf,
        has_text=has_text,
    )
    return query.order_by(ProblemStatement.id.desc()).offset(skip).limit(limit).all()


def get_problem_statements_count(
    db: Session,
    category: Optional[str] = None,
    difficulty: Optional[str] = None,
    state_name: Optional[str] = None,
    department: Optional[str] = None,
    search: Optional[str] = None,
    has_pdf: Optional[bool] = None,
    has_text: Optional[bool] = None,
) -> int:
    query = db.query(func.count(ProblemStatement.id))
    query = _apply_filters(
        query,
        category=category,
        difficulty=difficulty,
        state_name=state_name,
        department=department,
        search=search,
        has_pdf=has_pdf,
        has_text=has_text,
    )
    return query.scalar() or 0


def get_problem_statement_categories(db: Session) -> List[str]:
    rows = (
        db.query(ProblemStatement.category)
        .filter(ProblemStatement.category.isnot(None), ProblemStatement.category != "")
        .distinct()
        .all()
    )
    return sorted([r[0] for r in rows if r[0]])


def get_problem_statement_states(db: Session) -> List[str]:
    rows = (
        db.query(ProblemStatement.state_name)
        .filter(ProblemStatement.state_name.isnot(None), ProblemStatement.state_name != "")
        .distinct()
        .all()
    )
    return sorted([r[0] for r in rows if r[0]])


def _sync_primary_file_url(db: Session, db_statement: ProblemStatement) -> None:
    first_att = (
        db.query(ProblemStatementAttachment)
        .filter(ProblemStatementAttachment.problem_statement_id == db_statement.id)
        .order_by(ProblemStatementAttachment.id.asc())
        .first()
    )
    db_statement.file_url = first_att.file_url if first_att else None


def create_problem_statement(
    db: Session,
    statement_in: ProblemStatementCreate,
    attachments_meta: Optional[List[Dict[str, Any]]] = None,
) -> ProblemStatement:
    attachments_meta = attachments_meta or []
    primary_url = statement_in.file_url or (attachments_meta[0]["file_url"] if attachments_meta else None)

    db_statement = ProblemStatement(
        title=statement_in.title,
        category=statement_in.category,
        department=statement_in.department,
        organization=statement_in.organization,
        difficulty=statement_in.difficulty,
        state_name=statement_in.state_name,
        district_name=statement_in.district_name,
        city=statement_in.city,
        published_date=statement_in.published_date or date.today(),
        description=statement_in.description,
        additional_info=statement_in.additional_info,
        file_url=primary_url,
    )
    db.add(db_statement)
    db.flush()

    for meta in attachments_meta:
        db.add(
            ProblemStatementAttachment(
                problem_statement_id=db_statement.id,
                filename=meta["filename"],
                file_url=meta["file_url"],
                file_size=meta.get("file_size"),
            )
        )

    db.commit()
    return get_problem_statement(db, db_statement.id)


def update_problem_statement(
    db: Session,
    id: int,
    statement_in: ProblemStatementUpdate,
    new_attachments_meta: Optional[List[Dict[str, Any]]] = None,
) -> Optional[ProblemStatement]:
    db_statement = get_problem_statement(db, id)
    if not db_statement:
        return None

    for field in (
        "title",
        "category",
        "department",
        "organization",
        "difficulty",
        "state_name",
        "district_name",
        "city",
        "published_date",
        "description",
        "additional_info",
    ):
        val = getattr(statement_in, field)
        if val is not None:
            setattr(db_statement, field, val)

    if statement_in.file_url == "__REMOVE__":
        db.query(ProblemStatementAttachment).filter(
            ProblemStatementAttachment.problem_statement_id == db_statement.id
        ).delete(synchronize_session=False)
        db_statement.file_url = None
    elif statement_in.file_url is not None:
        db_statement.file_url = statement_in.file_url

    if new_attachments_meta:
        for meta in new_attachments_meta:
            db.add(
                ProblemStatementAttachment(
                    problem_statement_id=db_statement.id,
                    filename=meta["filename"],
                    file_url=meta["file_url"],
                    file_size=meta.get("file_size"),
                )
            )
        db.flush()
        _sync_primary_file_url(db, db_statement)

    db.commit()
    return get_problem_statement(db, id)


def add_attachments(
    db: Session,
    statement_id: int,
    attachments_meta: List[Dict[str, Any]],
) -> Optional[ProblemStatement]:
    db_statement = get_problem_statement(db, statement_id)
    if not db_statement:
        return None
    for meta in attachments_meta:
        db.add(
            ProblemStatementAttachment(
                problem_statement_id=statement_id,
                filename=meta["filename"],
                file_url=meta["file_url"],
                file_size=meta.get("file_size"),
            )
        )
    db.flush()
    _sync_primary_file_url(db, db_statement)
    db.commit()
    return get_problem_statement(db, statement_id)


def get_attachment(db: Session, statement_id: int, attachment_id: int) -> Optional[ProblemStatementAttachment]:
    return (
        db.query(ProblemStatementAttachment)
        .filter(
            ProblemStatementAttachment.id == attachment_id,
            ProblemStatementAttachment.problem_statement_id == statement_id,
        )
        .first()
    )


def delete_attachment(db: Session, statement_id: int, attachment_id: int) -> Optional[str]:
    att = get_attachment(db, statement_id, attachment_id)
    if not att:
        return None
    removed_url = att.file_url
    db.delete(att)
    db.flush()
    db_statement = db.query(ProblemStatement).filter(ProblemStatement.id == statement_id).first()
    if db_statement:
        _sync_primary_file_url(db, db_statement)
    db.commit()
    return removed_url


def delete_problem_statement(db: Session, id: int) -> bool:
    db_statement = db.query(ProblemStatement).filter(ProblemStatement.id == id).first()
    if not db_statement:
        return False
    db.delete(db_statement)
    db.commit()
    return True
