"""All storage is naive UTC; "today" and working hours use the team's time zone."""
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from app.config import settings


def now() -> datetime:
    return datetime.utcnow()


def tz() -> ZoneInfo:
    return ZoneInfo(settings.DAILY_PLAN_TIMEZONE)


def to_local(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc).astimezone(tz())


def to_utc(value: datetime) -> datetime:
    """A value without an offset is taken as team-local time."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=tz())
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def today() -> date:
    return to_local(now()).date()


def end_of_work(day: date) -> datetime:
    return to_utc(datetime.combine(day, time(settings.DAILY_PLAN_WORK_END)))


def iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat(timespec="seconds") + "Z" if value else None


def working_hours_between(start: datetime, end: datetime) -> float:
    a, b = to_local(start), to_local(end)
    total, day = 0.0, a.date()
    while day <= b.date() and (day - a.date()).days < 31:
        lo = datetime.combine(day, time(settings.DAILY_PLAN_WORK_START), tzinfo=a.tzinfo)
        hi = datetime.combine(day, time(settings.DAILY_PLAN_WORK_END), tzinfo=a.tzinfo)
        total += max(0.0, (min(hi, b) - max(lo, a)).total_seconds()) / 3600
        day += timedelta(days=1)
    return total
