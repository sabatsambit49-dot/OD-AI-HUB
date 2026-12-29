"""Who may use Marketing Studio and the resource centre, and the starting content."""
from sqlalchemy.orm import Session

from app.models.marketing import Brand, ResourceTool, Snippet
from app.models.work import WorkMember, WorkRole

MARKETING = ("marketing.create", "marketing.approve", "marketing.manage")


def marketing_rights(db: Session, user) -> set:
    """The marketing permissions a person holds through any of their team roles."""
    if user.role == "admin":
        return set(MARKETING)
    held = set()
    for member in db.query(WorkMember).filter(WorkMember.user_id == user.id):
        held.update(p for p in (member.role.permissions or []) if p in MARKETING)
    from app.services.overrides import apply
    return apply(db, user.id, held) & set(MARKETING)


def is_staff(db: Session, user) -> bool:
    return user.role == "admin" or db.query(WorkMember.id).filter(WorkMember.user_id == user.id).first() is not None


TOOLS = (
    ("ChatGPT", "https://chatgpt.com", "AI writing"),
    ("Gemini", "https://gemini.google.com", "AI writing"),
    ("Claude", "https://claude.ai", "AI writing"),
    ("Canva", "https://www.canva.com", "Design"),
    ("Figma", "https://www.figma.com", "Design"),
    ("Meta Business Suite", "https://business.facebook.com", "Social media"),
    ("LinkedIn", "https://www.linkedin.com", "Social media"),
    ("YouTube Studio", "https://studio.youtube.com", "Social media"),
)

_BRIEF = ("Brand: {brand}\nAbout: {description}\nAudience: {audience}\nObjective: {objective}\n"
          "Tone: {tone}\nLanguage: {language}\nExtra instructions: {instructions}")
TEMPLATES = (
    ("Reel script", "Instagram", "Act as a social media strategist. Write a {duration} {platform} reel script "
                                 "with a hook, scenes, on-screen text and a call to action.\n\n" + _BRIEF),
    ("Post caption", "Instagram", "Write 3 options for a {platform} {content_type} caption, each with "
                                  "suitable hashtags.\n\n" + _BRIEF),
    ("Professional announcement", "LinkedIn", "Write a {platform} announcement that is clear and factual, "
                                              "with a short opening line and a call to action.\n\n" + _BRIEF),
    ("Video title and description", "YouTube", "Suggest 5 titles and write a description and tags for a "
                                               "{platform} {content_type}.\n\n" + _BRIEF),
)


def ensure_marketing_defaults(db: Session) -> None:
    """Runs its setup once: only while there are no brands, tools or templates."""
    if db.query(Brand).first() or db.query(ResourceTool).first() or db.query(Snippet).first():
        return
    db.add_all([Brand(name="OD AI Hub"), Brand(name="Ciinzo")])
    db.add_all(ResourceTool(name=n, url=u, category=c) for n, u, c in TOOLS)
    db.add_all(Snippet(title=t, kind="prompt", category=c, body=b) for t, c, b in TEMPLATES)

    roles = {r.name: r for r in db.query(WorkRole)}
    if "Marketing Head" not in roles:
        db.add(WorkRole(name="Marketing Head", permissions=["tasks.view_team", "tasks.assign", *MARKETING]))
    writer = roles.get("Social Media Executive")
    if writer and not set(writer.permissions or []) & set(MARKETING):
        writer.permissions = [*(writer.permissions or []), "marketing.create"]
    db.commit()
