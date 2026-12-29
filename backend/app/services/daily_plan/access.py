"""The one place that decides who may see or change what. Every route goes through it."""
from dataclasses import dataclass, field
from typing import Optional, Set

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.daily_plan import DpPerson, DpTeam
from app.models.user import User
from app.utils.auth_utils import get_current_user


def deny(detail: str = "You do not have access to this."):
    raise HTTPException(status_code=403, detail=detail)


@dataclass
class Actor:
    user: User
    person: Optional[DpPerson]
    is_owner: bool
    managed: Set[int] = field(default_factory=set)
    led: Set[int] = field(default_factory=set)
    planning_led: Set[int] = field(default_factory=set)

    @property
    def name(self) -> str:
        return self.person.name if self.person else self.user.username

    @property
    def level(self) -> Optional[str]:
        if self.is_owner:
            return "owner"
        if self.managed or (self.person and self.person.access_level == "manager"):
            return "manager"
        if self.led:
            return "lead"
        return "member" if self.person else None

    def sees_team(self, team_id: int) -> bool:
        return self.is_owner or team_id in self.managed or team_id in self.led

    def plans_team(self, team_id: int) -> bool:
        return self.is_owner or team_id in self.managed or team_id in self.planning_led

    def manages_team(self, team_id: int) -> bool:
        return self.is_owner or team_id in self.managed

    def need_view(self, team_id: int):
        if not self.sees_team(team_id):
            deny("You can only see your own teams.")

    def need_plan(self, team_id: int):
        if not self.plans_team(team_id):
            deny("You cannot write or approve plans for this team.")

    def need_manage(self, team_id: int):
        if not self.manages_team(team_id):
            deny("Only the owner or this team's manager can do that.")


def build_actor(db: Session, user: User) -> Actor:
    person = db.query(DpPerson).filter(DpPerson.user_id == user.id, DpPerson.active.is_(True)).first()
    actor = Actor(user=user, person=person, is_owner=user.role == "admin")
    if person:
        for team in db.query(DpTeam).filter(DpTeam.active.is_(True)):
            if person.access_level == "manager" and team.manager_person_id == person.id:
                actor.managed.add(team.id)
            if team.lead_person_id == person.id:
                actor.led.add(team.id)
                if team.lead_can_plan:
                    actor.planning_led.add(team.id)
    return actor


def get_actor(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Actor:
    return build_actor(db, user)
