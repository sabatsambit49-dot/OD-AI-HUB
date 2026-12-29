"""Account security, per-person permissions, email outbox, team chat and social statistics."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Date, DateTime, Boolean, ForeignKey, JSON, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database.base import Base


def _user(**kwargs):
    return Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, **kwargs)


class AccountToken(Base):
    """A one-time link: invite, email verification or password reset. Only its hash is kept."""
    __tablename__ = "od_account_tokens"

    id = Column(Integer, primary_key=True)
    kind = Column(String(10), nullable=False)
    token_hash = Column(String(64), nullable=False, unique=True)
    user_id = _user()
    data = Column(JSON, nullable=False, default=dict)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime)


class AccountSecurity(Base):
    __tablename__ = "od_account_security"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    totp_secret = Column(String(64))
    totp_on = Column(Boolean, nullable=False, default=False)
    totp_last = Column(Integer, nullable=False, default=0)      # a code works once
    email_verified = Column(Boolean, nullable=False, default=False)
    email_alerts = Column(Boolean, nullable=False, default=True)


class AppSetting(Base):
    __tablename__ = "od_settings"

    key = Column(String(40), primary_key=True)
    value = Column(String(200), nullable=False)


class UserPermission(Base):
    """An exception for one person: a permission added or taken away, optionally until a date."""
    __tablename__ = "od_user_permissions"
    __table_args__ = (UniqueConstraint("user_id", "permission"),)

    id = Column(Integer, primary_key=True)
    user_id = _user(nullable=False)
    permission = Column(String(40), nullable=False)
    allow = Column(Boolean, nullable=False)
    expires_at = Column(DateTime)


class EmailOutbox(Base):
    __tablename__ = "od_email_outbox"

    id = Column(Integer, primary_key=True)
    to = Column(String(200), nullable=False)
    subject = Column(String(200), nullable=False)
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    sent_at = Column(DateTime)
    attempts = Column(Integer, nullable=False, default=0)


class Channel(Base):
    __tablename__ = "od_channels"

    id = Column(Integer, primary_key=True)
    name = Column(String(80), nullable=False)
    private = Column(Boolean, nullable=False, default=False)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    members = relationship("ChannelMember", cascade="all, delete-orphan")


class ChannelMember(Base):
    """Who is in a private channel, and how far each person has read in any channel."""
    __tablename__ = "od_channel_members"
    __table_args__ = (UniqueConstraint("channel_id", "user_id"),)

    id = Column(Integer, primary_key=True)
    channel_id = Column(Integer, ForeignKey("od_channels.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = _user(nullable=False)
    last_read_id = Column(Integer, nullable=False, default=0)
    user = relationship("User")


class ChatMessage(Base):
    __tablename__ = "od_messages"

    id = Column(Integer, primary_key=True)
    channel_id = Column(Integer, ForeignKey("od_channels.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User")


class SentReminder(Base):
    __tablename__ = "od_sent_reminders"

    key = Column(String(80), primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ContentStat(Base):
    __tablename__ = "od_content_stats"
    __table_args__ = (UniqueConstraint("content_id", "day"),)

    id = Column(Integer, primary_key=True)
    content_id = Column(Integer, ForeignKey("mkt_content.id", ondelete="CASCADE"), nullable=False, index=True)
    day = Column(Date, nullable=False)
    views = Column(Integer, nullable=False, default=0)
    likes = Column(Integer, nullable=False, default=0)
    comments = Column(Integer, nullable=False, default=0)
    shares = Column(Integer, nullable=False, default=0)
