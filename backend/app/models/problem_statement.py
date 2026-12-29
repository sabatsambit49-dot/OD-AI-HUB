from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Text, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database.base import Base


class ProblemStatement(Base):
    __tablename__ = "problem_statements"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False, index=True)
    category = Column(String, nullable=True, index=True)
    department = Column(String, nullable=True, index=True)
    organization = Column(String, nullable=True)
    difficulty = Column(String, nullable=True)
    state_name = Column(String, nullable=True, index=True)
    district_name = Column(String, nullable=True, index=True)
    city = Column(String, nullable=True, index=True)
    published_date = Column(Date, nullable=True, default=date.today)
    description = Column(Text, nullable=True)
    additional_info = Column(Text, nullable=True)
    file_url = Column(String, nullable=True)  # Primary PDF URL for backward compatibility
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    attachments = relationship(
        "ProblemStatementAttachment",
        back_populates="problem_statement",
        cascade="all, delete-orphan",
        order_by="ProblemStatementAttachment.id.asc()",
    )


class ProblemStatementAttachment(Base):
    __tablename__ = "problem_statement_attachments"

    id = Column(Integer, primary_key=True, index=True)
    problem_statement_id = Column(
        Integer,
        ForeignKey("problem_statements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    filename = Column(String, nullable=False)
    file_url = Column(String, nullable=False)
    file_size = Column(Integer, nullable=True)
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    problem_statement = relationship("ProblemStatement", back_populates="attachments")
