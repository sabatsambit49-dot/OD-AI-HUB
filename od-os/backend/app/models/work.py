"""Staff work management: teams, roles, tasks and bugs.

A person (User) belongs to any number of teams, with one role in each. A role is a
row holding a list of permissions, so new job roles are added from the screen.
"""
from datetime import datetime
from sqlalchemy import Boolean, Column, Integer, String, Text, Date, DateTime, ForeignKey, JSON, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database.base import Base

ORGANISATIONS = ("OD AI HUB", "Ciinzo")

PERMISSIONS = {
    "ai.train": "Teach the assistant its answers",
    "tasks.view_team": "See the team's tasks",
    "tasks.assign": "Give tasks to team members",
    "bugs.view": "See bugs",
    "bugs.report": "Report bugs",
    "bugs.manage": "Change any bug's status and who fixes it",
    "data.entry": "Add, edit and import college data (Management Console)",
    "projects.manage": "Projects: create and manage every project",
    "announce.post": "Post announcements",
    "docs.manage": "Change or delete anyone's documents",
    "approvals.decide": "Approve or reject requests",
    "hr.manage": "HR: profiles, leave, attendance, reviews, onboarding",
    "finance.manage": "Finance: expenses, revenue, fees, vendors, budgets",
    "learning.manage": "Learning and internships: courses, students, grades",
    "marketing.create": "Marketing: plan and write content",
    "marketing.approve": "Marketing: review and approve other people's content",
    "marketing.manage": "Marketing: manage brands, campaigns and tool links",
}

TASK_STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")
BUG_STATUSES = ("open", "in_progress", "fixed", "closed", "rejected")
SEVERITIES = ("low", "medium", "high", "critical")


def _user_fk(**kwargs):
    return Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, **kwargs)


class WorkTeam(Base):
    __tablename__ = "work_teams"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    organisation = Column(String(50), nullable=False)


class WorkRole(Base):
    __tablename__ = "work_roles"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    permissions = Column(JSON, nullable=False, default=list)


class WorkMember(Base):
    __tablename__ = "work_members"
    __table_args__ = (UniqueConstraint("user_id", "team_id"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    team_id = Column(Integer, ForeignKey("work_teams.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = Column(Integer, ForeignKey("work_roles.id"), nullable=False)
    expires_at = Column(DateTime)      # set for a temporary role

    user = relationship("User")
    team = relationship("WorkTeam")
    role = relationship("WorkRole")


class WorkTask(Base):
    __tablename__ = "work_tasks"

    id = Column(Integer, primary_key=True)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    priority = Column(String(10), nullable=False, default="medium")
    status = Column(String(20), nullable=False, default="todo", index=True)
    due_date = Column(Date)
    # No team means a personal to-do: only its owner and admins see it.
    team_id = Column(Integer, ForeignKey("work_teams.id", ondelete="SET NULL"), index=True)
    assignee_id = _user_fk()
    created_by_id = _user_fk()
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)

    team = relationship("WorkTeam")
    assignee = relationship("User", foreign_keys=[assignee_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    comments = relationship("WorkTaskComment", cascade="all, delete-orphan", order_by="WorkTaskComment.id")


class WorkTaskComment(Base):
    __tablename__ = "work_task_comments"

    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey("work_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = _user_fk()
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    author = relationship("User")


class WorkNotification(Base):
    __tablename__ = "work_notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    text = Column(String(400), nullable=False)
    link = Column(String(200), nullable=False)
    is_read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class WorkBug(Base):
    __tablename__ = "work_bugs"

    id = Column(Integer, primary_key=True)
    title = Column(String(200), nullable=False)
    area = Column(String(100))
    steps = Column(Text, nullable=False)
    expected = Column(Text)
    actual = Column(Text)
    severity = Column(String(10), nullable=False, default="medium")
    status = Column(String(20), nullable=False, default="open", index=True)
    organisation = Column(String(50), nullable=False, index=True)
    team_id = Column(Integer, ForeignKey("work_teams.id", ondelete="SET NULL"))
    reporter_id = _user_fk()
    assignee_id = _user_fk()
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    team = relationship("WorkTeam")
    reporter = relationship("User", foreign_keys=[reporter_id])
    assignee = relationship("User", foreign_keys=[assignee_id])
    comments = relationship("WorkBugComment", cascade="all, delete-orphan", order_by="WorkBugComment.id")


class WorkBugComment(Base):
    __tablename__ = "work_bug_comments"

    id = Column(Integer, primary_key=True)
    bug_id = Column(Integer, ForeignKey("work_bugs.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = _user_fk()
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    author = relationship("User")
