"""What the administrator teaches the assistant, and what it was asked but didn't know."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, JSON
from app.database.base import Base


class Training(Base):
    __tablename__ = "od_training"

    id = Column(Integer, primary_key=True)
    kind = Column(String(10), nullable=False, default="answer")   # "answer", or a "task" to run on a document
    question = Column(String(500), nullable=False)
    other_ways = Column(Text, nullable=False, default="")     # one per line
    answer = Column(Text, nullable=False)
    agent = Column(String(30), nullable=False, default="all")
    active = Column(Boolean, nullable=False, default=True)
    used = Column(Integer, nullable=False, default=0)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Untaught(Base):
    """A question the taught assistant couldn't answer. No user is stored with it."""
    __tablename__ = "od_untaught"

    id = Column(Integer, primary_key=True)
    key = Column(String(500), nullable=False, unique=True)
    question = Column(String(500), nullable=False)
    times = Column(Integer, nullable=False, default=1)
    last_at = Column(DateTime, default=datetime.utcnow)
    askers = Column(JSON, default=list)          # told when it gets an answer; never shown to the trainer


class Upload(Base):
    """The text of a file someone attached to a chat. Only they can use it."""
    __tablename__ = "od_ai_uploads"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    pages = Column(Integer, nullable=False, default=0)
    text = Column(Text, nullable=False)
