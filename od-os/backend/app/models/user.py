from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean
from sqlalchemy.orm import object_session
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

    @property
    def can_market(self):
        from app.services.marketing_access import marketing_rights
        return bool(marketing_rights(object_session(self), self))

    @property
    def is_staff(self):
        from app.services.marketing_access import is_staff
        return is_staff(object_session(self), self)

    @property
    def can_enter_data(self) -> bool:
        from app.services.work_access import can_enter_data
        return can_enter_data(object_session(self), self)
