from datetime import datetime, UTC
from sqlalchemy import Column, Integer, String, Text, DateTime
from app.database.base import Base


def _utcnow_naive():
    return datetime.now(UTC).replace(tzinfo=None)


class AuditLog(Base):
    """Tracks administrative changes (who performed them, what changed, and when)."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    entity_type = Column(String(60), nullable=False, index=True)
    entity_id = Column(Integer, nullable=True, index=True)
    entity_name = Column(String(300), nullable=True)
    action = Column(String(40), nullable=False, index=True)
    performed_by_id = Column(Integer, nullable=True)
    performed_by_username = Column(String(120), nullable=False, index=True)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow_naive, index=True)
