"""Who may see and do what in the work system. All permission rules live here."""
from sqlalchemy.orm import Session

from app.models.work import WorkMember, WorkRole, WorkTeam, ORGANISATIONS


class Access:
    def __init__(self, db: Session, user):
        self.user = user
        self.is_admin = user.role == "admin"
        self.memberships = db.query(WorkMember).filter(WorkMember.user_id == user.id).all()
        from app.services.overrides import exceptions
        self.added, self.removed = (set(), set()) if self.is_admin else exceptions(db, user.id)
        self._all_team_ids = {t.id for t in db.query(WorkTeam)} if self.is_admin else set()

    @property
    def team_ids(self) -> set:
        return {m.team_id for m in self.memberships}

    def teams_with(self, permission: str) -> set:
        if self.is_admin:
            return set(self._all_team_ids)
        if permission in self.removed:
            return set()
        if permission in self.added:
            return self.team_ids
        return {m.team_id for m in self.memberships if permission in (m.role.permissions or [])}

    def bug_orgs(self, permission: str) -> set:
        """Bug permissions cover every bug of the organisation whose team grants them."""
        if self.is_admin:
            return set(ORGANISATIONS)
        wanted = {permission}
        if permission == "bugs.view":  # reporting or managing implies seeing
            wanted |= {"bugs.report", "bugs.manage"}
        wanted -= self.removed
        if wanted & self.added:
            return {m.team.organisation for m in self.memberships}
        return {m.team.organisation for m in self.memberships if wanted & set(m.role.permissions or [])}

    def can_see_task(self, task) -> bool:
        return (self.is_admin or task.assignee_id == self.user.id or task.created_by_id == self.user.id
                or task.team_id in self.teams_with("tasks.view_team"))

    def can_edit_task(self, task) -> bool:
        """Change what the task says or who it is for (not merely its progress)."""
        return self.is_admin or task.created_by_id == self.user.id or task.team_id in self.teams_with("tasks.assign")


DEFAULT_ROLES = {
    "Team Lead": ["tasks.view_team", "tasks.assign"],
    "Social Media Executive": [],
    "QA Lead": ["tasks.view_team", "tasks.assign", "bugs.view", "bugs.report", "bugs.manage"],
    "Tester": ["bugs.view", "bugs.report"],
    "Developer": ["bugs.view", "bugs.manage"],
    "Data Entry": ["data.entry"],
}
DEFAULT_TEAMS = (("Social Media", "OD AI HUB"), ("Data Entry", "OD AI HUB"), ("Ciinzo Testing", "Ciinzo"))


def can_enter_data(db: Session, user) -> bool:
    """College data only. Deleting, and the public website, need more than this."""
    if user.role in ("admin", "editor"):
        return True
    from app.services.overrides import exceptions
    added, removed = exceptions(db, user.id)
    if "data.entry" in removed:
        return False
    if "data.entry" in added:
        return True
    return any("data.entry" in (m.role.permissions or [])
               for m in db.query(WorkMember).filter(WorkMember.user_id == user.id))


def ensure_work_defaults(db: Session) -> None:
    """Starting teams and roles, only for a database that has none; admins can change them."""
    if db.query(WorkRole).first() or db.query(WorkTeam).first():
        return
    db.add_all(WorkRole(name=n, permissions=p) for n, p in DEFAULT_ROLES.items())
    db.add_all(WorkTeam(name=n, organisation=o) for n, o in DEFAULT_TEAMS)
    db.commit()
