"""OD Intelligence: queued requests to the local model, their review, and each person's preferences."""
from datetime import datetime
from sqlalchemy import Boolean, Column, Integer, String, Text, DateTime, ForeignKey, JSON, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database.base import Base


class AiJob(Base):
    __tablename__ = "ai_jobs"
    __table_args__ = (UniqueConstraint("user_id", "request_id"),)  # a resent request is not run twice

    id = Column(Integer, primary_key=True)
    request_id = Column(String(64), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    agent = Column(String(30), nullable=False)
    skill = Column(String(30), nullable=False)
    scope = Column(String(40), nullable=False, default="")   # brand:3, project:2 or nothing
    input = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="waiting", index=True)
    output = Column(Text)
    error = Column(String(300))
    sources = Column(JSON, nullable=False, default=list)     # what the answer was given to read
    review = Column(String(20), nullable=False, default="", index=True)
    revision = Column(Text)                                  # the approved wording
    review_note = Column(String(1000))
    reviewer_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    applied = Column(String(100))                            # set once it has changed something in OD OS
    thread_id = Column(Integer, index=True)                  # the first request of the chat
    knowledge = Column(String(100))                          # a document folder to read from
    taught = Column(Boolean, default=False)      # answered from the training table, without the model
    task_id = Column(Integer)          # a taught task
    upload_id = Column(Integer)        # an attached document
    rating = Column(Integer)                                 # 1 good, -1 poor
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    started_at = Column(DateTime)
    finished_at = Column(DateTime)

    user = relationship("User", foreign_keys=[user_id])
    reviewer = relationship("User", foreign_keys=[reviewer_id])


class AiPreference(Base):
    __tablename__ = "ai_preferences"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    text = Column(String(600), nullable=False, default="")
