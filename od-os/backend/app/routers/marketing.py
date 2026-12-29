"""Marketing Studio: brands, campaigns, content with an approval flow, and the resource centre."""
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models import marketing as m
from app.models.user import User
from app.models.work import WorkMember, WorkNotification
from app.schemas.marketing import BrandIn, CampaignIn, ContentIn, MoveIn, SnippetIn, ToolIn
from app.services.marketing_access import is_staff, marketing_rights
from app.utils.auth_utils import get_current_user

router = APIRouter(tags=["Marketing and Resources"])

EDITABLE = ("idea", "draft", "changes")
# status -> the statuses it can be reached from
FLOW = {
    "draft": ("idea", "changes", "review", "approved", "scheduled"),
    "review": EDITABLE,
    "changes": ("review",),
    "approved": ("review",),
    "scheduled": ("approved", "scheduled"),
    "published": ("approved", "scheduled"),
}


def _deny(message="You don't have permission to do that."):
    raise HTTPException(status_code=403, detail=message)


def _bad(message):
    raise HTTPException(status_code=400, detail=message)


def _get(db, model, item_id, label):
    item = db.get(model, item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"{label} not found")
    return item


class Member:
    def __init__(self, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
        self.user, self.db = user, db
        self.rights = marketing_rights(db, user)

    def need(self, *rights):
        if not self.rights:
            _deny("Your role doesn't include marketing.")
        if rights and not self.rights & {f"marketing.{r}" for r in rights}:
            _deny()

    def involved(self, item) -> bool:
        return self.user.id in (item.created_by_id, item.assignee_id, item.designer_id)


def _person(user):
    return {"id": user.id, "username": user.username} if user else None


def _row(item, columns):
    return {c: getattr(item, c) for c in columns}


BRAND_FIELDS = ("id", "name", "description", "audience", "tone", "colors", "fonts", "guidelines", "links")
CAMPAIGN_FIELDS = ("id", "brand_id", "name", "objective", "audience", "start_date", "end_date", "budget", "results")
CONTENT_FIELDS = ("id", "brand_id", "campaign_id", "title", "platform", "content_type", "brief", "caption", "hashtags",
                  "creative_url", "publish_at", "status", "review_note", "published_url", "assignee_id",
                  "designer_id", "created_by_id", "updated_at")


def _content(item, history=False):
    out = _row(item, CONTENT_FIELDS)
    out.update(brand_name=item.brand.name, campaign_name=item.campaign.name if item.campaign else None,
               created_by=_person(item.created_by), assignee=_person(item.assignee), designer=_person(item.designer))
    if history:
        out["history"] = [{"action": e.action, "note": e.note, "at": e.created_at.isoformat() + "Z",
                           "by": e.user.username if e.user else None} for e in item.history]
    return out


def _tell(db: Session, actor: User, item, text: str, user_ids):
    for user_id in set(user_ids) - {None, actor.id}:
        person = db.get(User, user_id)
        if person and person.is_approved and marketing_rights(db, person):
            db.add(WorkNotification(user_id=user_id, text=f"{actor.username} {text}: {item.title}"[:400],
                                    link=f"/marketing?item={item.id}"))


def _staff_with(db: Session, right: str) -> list:
    ids = {member.user_id for member in db.query(WorkMember) if right in (member.role.permissions or [])}
    ids |= {i for (i,) in db.query(User.id).filter(User.role == "admin")}
    return list(ids)


# ---------------------------------------------------------------- overview

@router.get("/marketing/me")
def marketing_me(who: Member = Depends()):
    who.need()
    people = [_person(u) for u in who.db.query(User).order_by(User.username) if u.is_approved and marketing_rights(who.db, u)]
    return {"rights": sorted(r.split(".")[1] for r in who.rights), "user_id": who.user.id,
            "is_admin": who.user.role == "admin", "people": people, "platforms": m.PLATFORMS,
            "content_types": m.CONTENT_TYPES, "statuses": m.CONTENT_STATUSES}


@router.get("/marketing/overview")
def overview(today: Optional[str] = None, brand_id: Optional[int] = None, who: Member = Depends()):
    who.need()
    try:
        start = datetime.strptime(today, "%Y-%m-%d") if today else datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    except ValueError:
        _bad("today must look like 2026-01-31")
    base = who.db.query(m.ContentItem)
    if brand_id:
        base = base.filter(m.ContentItem.brand_id == brand_id)
    counts = dict(base.with_entities(m.ContentItem.status, func.count()).group_by(m.ContentItem.status).all())
    upcoming = (base.filter(m.ContentItem.publish_at >= start, m.ContentItem.publish_at < start + timedelta(days=7),
                            m.ContentItem.status != "published")
                .order_by(m.ContentItem.publish_at).limit(50).all())
    waiting = base.filter(m.ContentItem.status == "review").order_by(m.ContentItem.updated_at).limit(50).all()
    mine = (base.filter(m.ContentItem.status.in_(EDITABLE),
                        (m.ContentItem.assignee_id == who.user.id) | (m.ContentItem.designer_id == who.user.id))
            .order_by(m.ContentItem.publish_at).limit(50).all())
    return {"counts": {s: counts.get(s, 0) for s in m.CONTENT_STATUSES},
            "upcoming": [_content(i) for i in upcoming], "waiting": [_content(i) for i in waiting],
            "mine": [_content(i) for i in mine]}


# ---------------------------------------------------------------- brands and campaigns

@router.get("/marketing/brands")
def brands(who: Member = Depends()):
    who.need()
    return [_row(b, BRAND_FIELDS) for b in who.db.query(m.Brand).order_by(m.Brand.id)]


def _save_brand(who, brand, body):
    clash = who.db.query(m.Brand).filter(func.lower(m.Brand.name) == body.name.lower()).first()
    if clash and clash.id != brand.id:
        raise HTTPException(status_code=409, detail="A brand with this name already exists.")
    for key, value in body.model_dump().items():
        setattr(brand, key, value)
    who.db.add(brand)
    who.db.commit()
    return _row(brand, BRAND_FIELDS)


@router.post("/marketing/brands", status_code=201)
def add_brand(body: BrandIn, who: Member = Depends()):
    who.need("manage")
    return _save_brand(who, m.Brand(), body)


@router.put("/marketing/brands/{item_id}")
def edit_brand(item_id: int, body: BrandIn, who: Member = Depends()):
    who.need("manage")
    return _save_brand(who, _get(who.db, m.Brand, item_id, "Brand"), body)


@router.delete("/marketing/brands/{item_id}", status_code=204)
def delete_brand(item_id: int, who: Member = Depends()):
    who.need("manage")
    brand = _get(who.db, m.Brand, item_id, "Brand")
    if (who.db.query(m.ContentItem.id).filter_by(brand_id=item_id).first()
            or who.db.query(m.Campaign.id).filter_by(brand_id=item_id).first()):
        raise HTTPException(status_code=409, detail="This brand has content or campaigns. Delete those first.")
    who.db.delete(brand)
    who.db.commit()


@router.get("/marketing/campaigns")
def campaigns(who: Member = Depends()):
    who.need()
    counts = {}
    for campaign_id, state, n in (who.db.query(m.ContentItem.campaign_id, m.ContentItem.status, func.count())
                                  .group_by(m.ContentItem.campaign_id, m.ContentItem.status)):
        total, done = counts.get(campaign_id, (0, 0))
        counts[campaign_id] = (total + n, done + (n if state == "published" else 0))
    rows = who.db.query(m.Campaign).options(joinedload(m.Campaign.brand)).order_by(m.Campaign.id.desc())
    return [{**_row(c, CAMPAIGN_FIELDS), "brand_name": c.brand.name,
             "content_total": counts.get(c.id, (0, 0))[0], "content_published": counts.get(c.id, (0, 0))[1]}
            for c in rows]


def _save_campaign(who, campaign, body):
    _get(who.db, m.Brand, body.brand_id, "Brand")
    if body.start_date and body.end_date and body.end_date < body.start_date:
        _bad("The campaign can't end before it starts.")
    if campaign.id and campaign.brand_id != body.brand_id and who.db.query(m.ContentItem.id).filter_by(campaign_id=campaign.id).first():
        _bad("This campaign has content, so its brand can't change.")
    for key, value in body.model_dump().items():
        setattr(campaign, key, value)
    who.db.add(campaign)
    who.db.commit()
    return _row(campaign, CAMPAIGN_FIELDS)


@router.post("/marketing/campaigns", status_code=201)
def add_campaign(body: CampaignIn, who: Member = Depends()):
    who.need("manage")
    return _save_campaign(who, m.Campaign(), body)


@router.put("/marketing/campaigns/{item_id}")
def edit_campaign(item_id: int, body: CampaignIn, who: Member = Depends()):
    who.need("manage")
    return _save_campaign(who, _get(who.db, m.Campaign, item_id, "Campaign"), body)


@router.delete("/marketing/campaigns/{item_id}", status_code=204)
def delete_campaign(item_id: int, who: Member = Depends()):
    who.need("manage")
    who.db.delete(_get(who.db, m.Campaign, item_id, "Campaign"))
    who.db.commit()


# ---------------------------------------------------------------- content

@router.get("/marketing/content")
def list_content(brand_id: Optional[int] = None, status: Optional[str] = None, month: Optional[str] = None,
                 who: Member = Depends()):
    who.need()
    query = who.db.query(m.ContentItem)
    if brand_id:
        query = query.filter(m.ContentItem.brand_id == brand_id)
    if status:
        query = query.filter(m.ContentItem.status == status)
    if month:
        try:
            start = datetime.strptime(month, "%Y-%m")
        except ValueError:
            _bad("month must look like 2026-01")
        end = (start + timedelta(days=32)).replace(day=1)
        query = query.filter(m.ContentItem.publish_at >= start, m.ContentItem.publish_at < end).order_by(m.ContentItem.publish_at)
    else:
        query = query.order_by(m.ContentItem.updated_at.desc())
    return [_content(i) for i in query.limit(500)]


@router.get("/marketing/content/{item_id}")
def get_content(item_id: int, who: Member = Depends()):
    who.need()
    return _content(_get(who.db, m.ContentItem, item_id, "Content"), history=True)


def _apply(who: Member, item, body: ContentIn):
    db = who.db
    _get(db, m.Brand, body.brand_id, "Brand")
    if body.campaign_id and _get(db, m.Campaign, body.campaign_id, "Campaign").brand_id != body.brand_id:
        _bad("That campaign belongs to another brand.")
    for user_id in (body.assignee_id, body.designer_id):
        if user_id:
            person = db.get(User, user_id)
            if not person or not person.is_approved or not marketing_rights(db, person):
                _bad("Choose people whose role includes marketing.")
    newly = {body.assignee_id, body.designer_id} - {item.assignee_id, item.designer_id}
    for key, value in body.model_dump(exclude={"is_idea"}).items():
        setattr(item, key, value)
    if item.publish_at and item.publish_at.tzinfo:
        item.publish_at = item.publish_at.replace(tzinfo=None)
    db.add(item)
    db.flush()
    _tell(db, who.user, item, "assigned you content", newly)


@router.post("/marketing/content", status_code=201)
def add_content(body: ContentIn, who: Member = Depends()):
    who.need("create")
    item = m.ContentItem(created_by_id=who.user.id, status="idea" if body.is_idea else "draft")
    _apply(who, item, body)
    item.history.append(m.ContentEvent(user_id=who.user.id, action="Created"))
    who.db.commit()
    return _content(item, history=True)


@router.put("/marketing/content/{item_id}")
def edit_content(item_id: int, body: ContentIn, who: Member = Depends()):
    who.need("create", "approve", "manage")
    item = _get(who.db, m.ContentItem, item_id, "Content")
    if item.status not in EDITABLE:
        _bad("Move it back to draft before changing it.")
    if not (who.involved(item) or who.rights & {"marketing.approve", "marketing.manage"}):
        _deny("Only the people working on this can change it.")
    _apply(who, item, body)
    item.history.append(m.ContentEvent(user_id=who.user.id, action="Edited"))
    who.db.commit()
    return _content(item, history=True)


@router.post("/marketing/content/{item_id}/move")
def move_content(item_id: int, body: MoveIn, who: Member = Depends()):
    who.need()
    db = who.db
    item = _get(db, m.ContentItem, item_id, "Content")
    target = body.status
    if item.status not in FLOW.get(target, ()):
        _bad(f"Content that is '{item.status}' can't be moved to '{target}'.")
    reviewer = bool(who.rights & {"marketing.approve"})

    if target in ("approved", "changes"):
        if not reviewer:
            _deny("Only a reviewer can approve or ask for changes.")
        if who.involved(item) and who.user.role != "admin":
            _deny("Someone else has to review your own content.")
        if target == "changes" and not body.note:
            _bad("Say what needs to change.")
    elif not (reviewer or "marketing.manage" in who.rights or (who.involved(item) and who.rights)):
        _deny("Only the people working on this can move it.")

    if target == "scheduled":
        when = (body.publish_at or item.publish_at)
        if not when:
            _bad("Choose the publishing date and time first.")
        item.publish_at = when.replace(tzinfo=None)
    if target == "published":
        item.published_url = body.published_url or item.published_url
    item.review_note = body.note if target == "changes" else None
    item.status = target
    item.history.append(m.ContentEvent(user_id=who.user.id, action=f"Moved to {target}", note=body.note))

    team = (item.created_by_id, item.assignee_id, item.designer_id)
    if target == "review":
        _tell(db, who.user, item, "sent content for review", _staff_with(db, "marketing.approve"))
    elif target in ("approved", "changes"):
        _tell(db, who.user, item, "approved" if target == "approved" else "asked for changes to", team)
    db.commit()
    return _content(item, history=True)


@router.delete("/marketing/content/{item_id}", status_code=204)
def delete_content(item_id: int, who: Member = Depends()):
    who.need()
    item = _get(who.db, m.ContentItem, item_id, "Content")
    own_unsent = item.created_by_id == who.user.id and item.status in ("idea", "draft")
    if not (own_unsent or "marketing.manage" in who.rights):
        _deny()
    who.db.delete(item)
    who.db.commit()


# ---------------------------------------------------------------- resource centre (all staff)

def staff(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    if not is_staff(db, user):
        _deny("The resource centre is for team members.")
    return user


def manager(user: User = Depends(staff), db: Session = Depends(get_db)) -> User:
    if "marketing.manage" not in marketing_rights(db, user):
        _deny()
    return user


@router.get("/resources")
def resources(user: User = Depends(staff), db: Session = Depends(get_db)):
    rights = marketing_rights(db, user)
    brand_fields = ("id", "name", "description", "audience", "tone")
    return {
        "can_manage": "marketing.manage" in rights,
        "tools": [_row(t, ("id", "name", "url", "category")) for t in db.query(m.ResourceTool).order_by(m.ResourceTool.id)],
        "snippets": [_row(s, ("id", "title", "kind", "category", "body")) for s in db.query(m.Snippet).order_by(m.Snippet.id)],
        # only what belongs in a prompt that leaves the company
        "brands": [_row(b, brand_fields) for b in db.query(m.Brand).order_by(m.Brand.id)],
        "platforms": m.PLATFORMS, "content_types": m.CONTENT_TYPES, "kinds": m.SNIPPET_KINDS,
    }


@router.post("/resources/tools", status_code=201)
def add_tool(body: ToolIn, user: User = Depends(manager), db: Session = Depends(get_db)):
    tool = m.ResourceTool(**body.model_dump())
    db.add(tool)
    db.commit()
    return _row(tool, ("id", "name", "url", "category"))


@router.delete("/resources/tools/{item_id}", status_code=204)
def delete_tool(item_id: int, user: User = Depends(manager), db: Session = Depends(get_db)):
    db.delete(_get(db, m.ResourceTool, item_id, "Tool"))
    db.commit()


@router.post("/resources/snippets", status_code=201)
def add_snippet(body: SnippetIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    snippet = m.Snippet(created_by_id=user.id, **body.model_dump())
    db.add(snippet)
    db.commit()
    return _row(snippet, ("id", "title", "kind", "category", "body"))


@router.delete("/resources/snippets/{item_id}", status_code=204)
def delete_snippet(item_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    snippet = _get(db, m.Snippet, item_id, "Template")
    if snippet.created_by_id != user.id and "marketing.manage" not in marketing_rights(db, user):
        _deny("Only its author or a manager can delete this.")
    db.delete(snippet)
    db.commit()
