from datetime import date, datetime
from typing import Optional
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import marketing as m


def _web_link(value):
    """Only http(s): a 'javascript:' link would run in the reader's browser."""
    value = (value or "").strip()
    if not value:
        return None
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Links must start with http:// or https://")
    return value


def _one_of(value, allowed, label):
    if value not in allowed:
        raise ValueError(f"{label} must be one of: {', '.join(allowed)}")
    return value


class _Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class BrandIn(_Strict):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=4000)
    audience: Optional[str] = Field(None, max_length=4000)
    tone: Optional[str] = Field(None, max_length=200)
    colors: Optional[str] = Field(None, max_length=200)
    fonts: Optional[str] = Field(None, max_length=200)
    guidelines: Optional[str] = Field(None, max_length=8000)
    links: Optional[str] = Field(None, max_length=4000)


class CampaignIn(_Strict):
    brand_id: int
    name: str = Field(min_length=1, max_length=200)
    objective: Optional[str] = Field(None, max_length=4000)
    audience: Optional[str] = Field(None, max_length=4000)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    budget: Optional[int] = Field(None, ge=0, le=1_000_000_000)
    results: Optional[str] = Field(None, max_length=8000)


class ContentIn(_Strict):
    brand_id: int
    campaign_id: Optional[int] = None
    title: str = Field(min_length=1, max_length=200)
    platform: str
    content_type: str
    brief: Optional[str] = Field(None, max_length=8000)
    caption: Optional[str] = Field(None, max_length=8000)
    hashtags: Optional[str] = Field(None, max_length=2000)
    creative_url: Optional[str] = Field(None, max_length=500)
    publish_at: Optional[datetime] = None
    assignee_id: Optional[int] = None
    designer_id: Optional[int] = None
    is_idea: bool = False

    _platform = field_validator("platform")(lambda v: _one_of(v, m.PLATFORMS, "Platform"))
    _type = field_validator("content_type")(lambda v: _one_of(v, m.CONTENT_TYPES, "Content type"))
    _link = field_validator("creative_url")(_web_link)


class MoveIn(_Strict):
    status: str
    note: Optional[str] = Field(None, max_length=2000)
    publish_at: Optional[datetime] = None
    published_url: Optional[str] = Field(None, max_length=500)

    _status = field_validator("status")(lambda v: _one_of(v, m.CONTENT_STATUSES, "Status"))
    _link = field_validator("published_url")(_web_link)


class ToolIn(_Strict):
    name: str = Field(min_length=1, max_length=100)
    url: str = Field(min_length=1, max_length=500)
    category: str = Field(min_length=1, max_length=50)

    _link = field_validator("url")(_web_link)


class SnippetIn(_Strict):
    title: str = Field(min_length=1, max_length=200)
    kind: str = "prompt"
    category: Optional[str] = Field(None, max_length=50)
    body: str = Field(min_length=1, max_length=8000)

    _kind = field_validator("kind")(lambda v: _one_of(v, m.SNIPPET_KINDS, "Kind"))
