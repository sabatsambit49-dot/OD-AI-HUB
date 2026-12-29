"""Marketing Studio (brands, campaigns, social content) and the shared resource centre."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database.base import Base

PLATFORMS = ("Instagram", "LinkedIn", "Facebook", "YouTube", "Website", "Other")
CONTENT_TYPES = ("Post", "Carousel", "Reel", "Story", "Video", "Short", "Blog", "Ad")
CONTENT_STATUSES = ("idea", "draft", "review", "changes", "approved", "scheduled", "published")
SNIPPET_KINDS = ("prompt", "caption", "hashtags", "script")


def _user_fk():
    return Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True)


class Brand(Base):
    __tablename__ = "mkt_brands"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False, unique=True)
    description = Column(Text)
    audience = Column(Text)
    tone = Column(String(200))
    colors = Column(String(200))
    fonts = Column(String(200))
    guidelines = Column(Text)
    links = Column(Text)


class Campaign(Base):
    __tablename__ = "mkt_campaigns"

    id = Column(Integer, primary_key=True)
    brand_id = Column(Integer, ForeignKey("mkt_brands.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    objective = Column(Text)
    audience = Column(Text)
    start_date = Column(Date)
    end_date = Column(Date)
    budget = Column(Integer)
    results = Column(Text)

    brand = relationship("Brand")


class ContentItem(Base):
    __tablename__ = "mkt_content"

    id = Column(Integer, primary_key=True)
    brand_id = Column(Integer, ForeignKey("mkt_brands.id", ondelete="CASCADE"), nullable=False, index=True)
    campaign_id = Column(Integer, ForeignKey("mkt_campaigns.id", ondelete="SET NULL"), index=True)
    title = Column(String(200), nullable=False)
    platform = Column(String(30), nullable=False)
    content_type = Column(String(30), nullable=False)
    brief = Column(Text)
    caption = Column(Text)
    hashtags = Column(Text)
    creative_url = Column(String(500))
    publish_at = Column(DateTime, index=True)   # local time, as typed
    status = Column(String(20), nullable=False, default="draft", index=True)
    created_by_id = _user_fk()
    assignee_id = _user_fk()
    designer_id = _user_fk()
    review_note = Column(Text)
    published_url = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    brand = relationship("Brand")
    campaign = relationship("Campaign")
    created_by = relationship("User", foreign_keys=[created_by_id])
    assignee = relationship("User", foreign_keys=[assignee_id])
    designer = relationship("User", foreign_keys=[designer_id])
    history = relationship("ContentEvent", cascade="all, delete-orphan", order_by="ContentEvent.id")


class ContentEvent(Base):
    __tablename__ = "mkt_content_events"

    id = Column(Integer, primary_key=True)
    content_id = Column(Integer, ForeignKey("mkt_content.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = _user_fk()
    action = Column(String(100), nullable=False)
    note = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")


class ResourceTool(Base):
    __tablename__ = "res_tools"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    url = Column(String(500), nullable=False)
    category = Column(String(50), nullable=False)


class Snippet(Base):
    """A reusable prompt template, caption, hashtag set or script."""
    __tablename__ = "res_snippets"

    id = Column(Integer, primary_key=True)
    title = Column(String(200), nullable=False)
    kind = Column(String(20), nullable=False, default="prompt")
    category = Column(String(50))
    body = Column(Text, nullable=False)
    created_by_id = _user_fk()
