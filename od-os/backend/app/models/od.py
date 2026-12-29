"""OD OS: projects, the module records (documents, leave, finance, learning...), attendance and the audit log."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Date, DateTime, ForeignKey, JSON, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database.base import Base

PROJECT_STATUSES = ("planning", "active", "on_hold", "completed", "archived")
BOARD = ("backlog", "todo", "in_progress", "review", "testing", "completed")


def _user_fk(**kwargs):
    return Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, **kwargs)


class Project(Base):
    __tablename__ = "od_projects"

    id = Column(Integer, primary_key=True)
    key = Column(String(8), nullable=False, unique=True)
    name = Column(String(150), nullable=False)
    organisation = Column(String(50), nullable=False)
    description = Column(Text)
    status = Column(String(20), nullable=False, default="planning")
    priority = Column(String(10), nullable=False, default="medium")
    lead_id = _user_fk()
    start_date = Column(Date)
    due_date = Column(Date)
    budget = Column(Integer)
    repo_url = Column(String(500))
    next_number = Column(Integer, nullable=False, default=101)

    lead = relationship("User")
    members = relationship("ProjectMember", cascade="all, delete-orphan")
    milestones = relationship("Milestone", cascade="all, delete-orphan", order_by="Milestone.due_date")
    sprints = relationship("Sprint", cascade="all, delete-orphan", order_by="Sprint.id")
    cards = relationship("ProjectTask", cascade="all, delete-orphan")


class ProjectMember(Base):
    __tablename__ = "od_project_members"
    __table_args__ = (UniqueConstraint("project_id", "user_id"),)

    id = Column(Integer, primary_key=True)
    project_id = Column(Integer, ForeignKey("od_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user = relationship("User")


class Milestone(Base):
    __tablename__ = "od_milestones"

    id = Column(Integer, primary_key=True)
    project_id = Column(Integer, ForeignKey("od_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    due_date = Column(Date)
    done = Column(Integer, nullable=False, default=0)


class Sprint(Base):
    __tablename__ = "od_sprints"

    id = Column(Integer, primary_key=True)
    project_id = Column(Integer, ForeignKey("od_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    goal = Column(String(500))
    start_date = Column(Date)
    end_date = Column(Date)


class ProjectTask(Base):
    """Places an ordinary work task on a project board, so it also shows in My Work."""
    __tablename__ = "od_project_tasks"

    id = Column(Integer, primary_key=True)
    project_id = Column(Integer, ForeignKey("od_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(Integer, ForeignKey("work_tasks.id", ondelete="CASCADE"), nullable=False, unique=True)
    number = Column(Integer, nullable=False)
    column = Column("board_column", String(20), nullable=False, default="backlog")
    estimate_hours = Column(Integer)
    reviewer_id = _user_fk()
    sprint_id = Column(Integer, ForeignKey("od_sprints.id", ondelete="SET NULL"))
    milestone_id = Column(Integer, ForeignKey("od_milestones.id", ondelete="SET NULL"))

    task = relationship("WorkTask")

    @property
    def board_column(self) -> str:
        """The task's own status wins, so finishing it in My Work moves the card too."""
        status = self.task.status
        if status == "done":
            return "completed"
        allowed = ("backlog", "todo") if status == "todo" else ("in_progress", "review", "testing")
        if self.column in allowed:
            return self.column
        return "todo" if status == "todo" else "in_progress"


class Record(Base):
    """One entry in any module; the module's definition says what `data` holds."""
    __tablename__ = "od_records"

    id = Column(Integer, primary_key=True)
    kind = Column(String(30), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    status = Column(String(30), nullable=False, default="", index=True)
    data = Column(JSON, nullable=False, default=dict)
    created_by_id = _user_fk()
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    created_by = relationship("User")


class Attendance(Base):
    __tablename__ = "od_attendance"
    __table_args__ = (UniqueConstraint("user_id", "day"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    day = Column(Date, nullable=False, index=True)
    check_in = Column(DateTime, nullable=False)
    check_out = Column(DateTime)
    note = Column(String(300))

    user = relationship("User")


class AuditLog(Base):
    __tablename__ = "od_audit_log"

    id = Column(Integer, primary_key=True)
    user_id = _user_fk()
    action = Column(String(200), nullable=False)
    kind = Column(String(30))
    record_id = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")
