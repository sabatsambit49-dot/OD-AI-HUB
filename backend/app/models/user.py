from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean
from sqlalchemy.orm import relationship
from app.database.base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    # 'pending' (registered, awaiting admin approval), 'viewer', 'editor', 'admin'
    role = Column(String, default="pending", nullable=False)
    # New registrations are NOT approved until an admin verifies them and assigns a role.
    is_approved = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    session_tokens = relationship("SessionToken", back_populates="user", cascade="all, delete-orphan")
