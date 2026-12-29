"""Team chat: open and private channels, with read receipts."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.models.od_extra import Channel, ChannelMember, ChatMessage
from app.models.user import User
from app.routers.od_records import current
from app.services.od_access import Who, notify

router = APIRouter(prefix="/os/chat", tags=["OD OS chat"])


def staff(who: Who = Depends(current)) -> Who:
    if not who.staff:
        raise HTTPException(status_code=403, detail="Chat is for team members.")
    return who


def _member(channel, user_id):
    return next((m for m in channel.members if m.user_id == user_id), None)


def _channel(who: Who, channel_id: int) -> Channel:
    channel = who.db.get(Channel, channel_id)
    if not channel or (channel.private and not _member(channel, who.user.id)):
        raise HTTPException(status_code=404, detail="Channel not found")
    return channel


@router.get("/channels")
def channels(who: Who = Depends(staff)):
    if not who.db.query(Channel).first():
        who.db.add(Channel(name="General", private=False))
        who.db.commit()
    out = []
    for c in who.db.query(Channel).order_by(Channel.id):
        mine = _member(c, who.user.id)
        if c.private and not mine:
            continue
        unread = who.db.query(func.count(ChatMessage.id)).filter(ChatMessage.channel_id == c.id, ChatMessage.id > (
            mine.last_read_id if mine else 0), ChatMessage.user_id != who.user.id).scalar()
        out.append({"id": c.id, "name": c.name, "private": c.private, "unread": unread,
                    "members": [m.user.username for m in c.members] if c.private else []})
    return out


class ChannelIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    private: bool = False
    member_ids: List[int] = []


@router.post("/channels", status_code=201)
def add_channel(body: ChannelIn, who: Who = Depends(staff)):
    channel = Channel(name=body.name.strip(), private=body.private, created_by_id=who.user.id)
    ids = {who.user.id} | (set(body.member_ids) if body.private else set())
    for user_id in ids:
        person = who.db.get(User, user_id)
        if person and Who(who.db, person).staff:
            channel.members.append(ChannelMember(user_id=user_id, last_read_id=0))
    who.db.add(channel)
    who.db.commit()
    return {"id": channel.id}


@router.get("/channels/{channel_id}/messages")
def messages(channel_id: int, who: Who = Depends(staff)):
    channel = _channel(who, channel_id)
    rows = (who.db.query(ChatMessage).filter(ChatMessage.channel_id == channel.id)
            .order_by(ChatMessage.id.desc()).limit(100).all())[::-1]
    out = []
    for r in rows:
        mine = r.user_id == who.user.id
        out.append({"id": r.id, "by": r.user.username if r.user else "someone who left", "mine": mine, "body": r.body,
                    "at": r.created_at.isoformat() + "Z",
                    # read receipts are shown to the sender only
                    "read_by": [m.user.username for m in channel.members
                                if m.user_id != r.user_id and m.last_read_id >= r.id] if mine else []})
    return out


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


@router.post("/channels/{channel_id}/messages", status_code=201)
def send(channel_id: int, body: MessageIn, who: Who = Depends(staff)):
    channel = _channel(who, channel_id)
    text = body.body.strip()
    message = ChatMessage(channel_id=channel.id, user_id=who.user.id, body=text)
    who.db.add(message)
    # @name alerts that person, if they can read the channel
    named = [u.id for u in who.db.query(User) if f"@{u.username.lower()}" in text.lower()
             and Who(who.db, u).staff and (not channel.private or _member(channel, u.id))]
    notify(who.db, who.user, named, f"mentioned you in {channel.name}", f"/os/chat?channel={channel.id}")
    who.db.commit()
    return {"id": message.id}


class ReadIn(BaseModel):
    last_id: int


@router.post("/channels/{channel_id}/read")
def read(channel_id: int, body: ReadIn, who: Who = Depends(staff)):
    channel = _channel(who, channel_id)
    newest = who.db.query(func.max(ChatMessage.id)).filter(ChatMessage.channel_id == channel.id).scalar() or 0
    mine = _member(channel, who.user.id)
    if not mine:
        mine = ChannelMember(user_id=who.user.id, last_read_id=0)
        channel.members.append(mine)
    mine.last_read_id = max(mine.last_read_id, min(body.last_id, newest))
    who.db.commit()
    return {"ok": True}
