"""Team Daily Plan tables (all prefixed dp_). No existing table is altered.

Timestamps are naive UTC. Task status is never stored: it is derived from the
append-only dp_task_events log.
"""
from datetime import datetime

from sqlalchemy import (Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint, event, text)

from app.database.base import Base


class DpRole(Base):
    __tablename__ = "dp_roles"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    name_key = Column(String(120), nullable=False, unique=True)
    manager_role_id = Column(Integer, ForeignKey("dp_roles.id", ondelete="SET NULL"), nullable=True)
    active = Column(Boolean, nullable=False, default=True)
    created_by_user_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DpRoleProfile(Base):
    """One row per version; the highest version is current."""
    __tablename__ = "dp_role_profiles"
    __table_args__ = (UniqueConstraint("role_id", "version"),)
    id = Column(Integer, primary_key=True)
    role_id = Column(Integer, ForeignKey("dp_roles.id", ondelete="CASCADE"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    responsibilities = Column(Text, nullable=False, default="[]")   # JSON lists
    allowed_task_types = Column(Text, nullable=False, default="[]")
    typical_tasks = Column(Text, nullable=False, default="[]")
    tools = Column(Text, nullable=False, default="[]")
    done_rules = Column(Text, nullable=False, default="[]")
    not_this_role = Column(Text, nullable=False, default="[]")
    default_daily_hours = Column(Float, nullable=False, default=7)
    updated_by_user_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DpTeam(Base):
    __tablename__ = "dp_teams"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    name_key = Column(String(120), nullable=False, unique=True)
    # Plain ids: dp_people already references dp_teams, a second FK back would be circular.
    manager_person_id = Column(Integer, nullable=True)
    lead_person_id = Column(Integer, nullable=True)
    lead_can_plan = Column(Boolean, nullable=False, default=False)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DpPerson(Base):
    """A staff member, linked to the existing login account (users stays untouched)."""
    __tablename__ = "dp_people"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    name = Column(String(160), nullable=False)
    phone = Column(String(30), nullable=True)
    team_id = Column(Integer, ForeignKey("dp_teams.id", ondelete="RESTRICT"), nullable=True, index=True)
    role_id = Column(Integer, ForeignKey("dp_roles.id", ondelete="RESTRICT"), nullable=True, index=True)
    daily_capacity_hours = Column(Float, nullable=True)   # empty -> role profile default
    access_level = Column(String(20), nullable=False, default="member")   # member | lead | manager
    notify_email = Column(Boolean, nullable=False, default=True)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DpManagerNote(Base):
    __tablename__ = "dp_manager_notes"
    id = Column(Integer, primary_key=True)
    author_user_id = Column(Integer, nullable=False)
    author_name = Column(String(120), nullable=False)
    team_id = Column(Integer, ForeignKey("dp_teams.id", ondelete="RESTRICT"), nullable=False, index=True)
    date = Column(Date, nullable=False)
    text = Column(Text, nullable=False)
    person_ids = Column(Text, nullable=False, default="[]")   # empty = whole team
    created_at = Column(DateTime, default=datetime.utcnow)


class DpPlan(Base):
    __tablename__ = "dp_plans"
    __table_args__ = (UniqueConstraint("team_id", "date"),)
    id = Column(Integer, primary_key=True)
    team_id = Column(Integer, ForeignKey("dp_teams.id", ondelete="RESTRICT"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    status = Column(String(20), nullable=False, default="draft")   # draft | approved | closed
    approved_by = Column(String(120), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    closed_by = Column(String(120), nullable=True)
    closed_at = Column(DateTime, nullable=True)
    summary_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DpTask(Base):
    __tablename__ = "dp_tasks"
    id = Column(Integer, primary_key=True)
    plan_id = Column(Integer, ForeignKey("dp_plans.id", ondelete="RESTRICT"), nullable=False, index=True)
    person_id = Column(Integer, ForeignKey("dp_people.id", ondelete="RESTRICT"), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)
    done_when = Column(Text, nullable=False)
    task_type = Column(String(60), nullable=True)
    estimate_h = Column(Float, nullable=False)
    due_at = Column(DateTime, nullable=False)
    priority = Column(String(10), nullable=False, default="medium")
    source_note_id = Column(Integer, ForeignKey("dp_manager_notes.id", ondelete="SET NULL"), nullable=True)
    source_quote = Column(Text, nullable=True)
    agent_run_id = Column(Integer, ForeignKey("dp_agent_runs.id", ondelete="SET NULL"), nullable=True, index=True)
    edited = Column(Boolean, nullable=False, default=False)
    carried_from_task_id = Column(Integer, ForeignKey("dp_tasks.id", ondelete="RESTRICT"), unique=True, nullable=True)
    carry_count = Column(Integer, nullable=False, default=0)
    state = Column(String(12), nullable=False, default="draft")   # draft | published | removed
    published_at = Column(DateTime, nullable=True)
    created_by = Column(String(120), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class DpTaskEvent(Base):
    __tablename__ = "dp_task_events"
    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey("dp_tasks.id", ondelete="RESTRICT"), nullable=False, index=True)
    kind = Column(String(20), nullable=False)
    pct = Column(Integer, nullable=True)
    comment = Column(Text, nullable=True)
    actor_user_id = Column(Integer, nullable=True)   # deliberately no FK: the log never changes
    actor_name = Column(String(120), nullable=False)
    at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)


class DpAgentRun(Base):
    __tablename__ = "dp_agent_runs"
    id = Column(Integer, primary_key=True)
    note_id = Column(Integer, ForeignKey("dp_manager_notes.id", ondelete="CASCADE"), nullable=False, index=True)
    model = Column(String(80), nullable=False)
    input_hash = Column(String(64), nullable=False)
    answers = Column(Text, nullable=True)
    output_json = Column(Text, nullable=True)
    edits_json = Column(Text, nullable=False, default="[]")
    status = Column(String(20), nullable=False)   # completed | failed
    error = Column(Text, nullable=True)
    created_by = Column(String(120), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class DpExternalLink(Base):
    __tablename__ = "dp_external_links"
    __table_args__ = (UniqueConstraint("local_type", "local_id", "system"),)
    id = Column(Integer, primary_key=True)
    local_type = Column(String(20), nullable=False)
    local_id = Column(Integer, nullable=False)
    system = Column(String(40), nullable=False)
    external_id = Column(String(120), nullable=False)
    synced_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class DpJob(Base):
    __tablename__ = "dp_jobs"
    id = Column(Integer, primary_key=True)
    kind = Column(String(30), nullable=False)
    idem_key = Column(String(200), nullable=False, unique=True)
    payload = Column(Text, nullable=False, default="{}")
    status = Column(String(12), nullable=False, default="pending", index=True)
    attempts = Column(Integer, nullable=False, default=0)
    run_after = Column(DateTime, nullable=False, default=datetime.utcnow)
    locked_at = Column(DateTime, nullable=True)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DpNotification(Base):
    __tablename__ = "dp_notifications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(30), nullable=False)
    title = Column(String(300), nullable=False)
    body = Column(Text, nullable=True)
    task_id = Column(Integer, nullable=True)
    dedupe_key = Column(String(200), nullable=False, unique=True)
    read_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DpTaskInbox(Base):
    """Hand-off table an external system may poll. Filled only when DAILY_PLAN_SYNC=inbox."""
    __tablename__ = "dp_task_inbox"
    id = Column(Integer, primary_key=True)
    idempotency_key = Column(String(80), nullable=False, unique=True)
    payload = Column(Text, nullable=False)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    ext_status = Column(String(20), nullable=True)      # written by the external system
    ext_status_at = Column(DateTime, nullable=True)     # UTC, written by the external system
    ext_applied_at = Column(DateTime, nullable=True)


def _refuse(*_args, **_kwargs):
    raise RuntimeError("dp_task_events is append-only")


event.listen(DpTaskEvent, "before_update", _refuse)
event.listen(DpTaskEvent, "before_delete", _refuse)


def install_guards(engine) -> None:
    """Database-level backstop for the append-only log (SQLite)."""
    if engine.dialect.name != "sqlite":
        return
    with engine.begin() as conn:
        for op in ("UPDATE", "DELETE"):
            conn.execute(text(
                f"CREATE TRIGGER IF NOT EXISTS dp_task_events_no_{op.lower()} BEFORE {op} ON dp_task_events "
                "BEGIN SELECT RAISE(ABORT, 'dp_task_events is append-only'); END"
            ))
