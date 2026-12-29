from app.crud.unique import ensure_unique
from sqlalchemy.orm import Session
from app.models.state import State
from app.schemas.state import StateCreate, StateUpdate

def get_state(db: Session, state_id: int):
    return db.query(State).filter(State.id == state_id).first()

def get_states(db: Session, skip: int = 0, limit: int = 5000):
    return db.query(State).offset(skip).limit(limit).all()

def create_state(db: Session, state_in: StateCreate):
    ensure_unique(db, State, {"name": state_in.name},
                  "This state already exists.")
    db_state = State(name=state_in.name)
    db.add(db_state)
    db.commit()
    db.refresh(db_state)
    return db_state

def update_state(db: Session, state_id: int, state_in: StateUpdate):
    db_state = get_state(db, state_id)
    if db_state:
        ensure_unique(db, State, {"name": state_in.name if getattr(state_in, "name", None) is not None else db_state.name},
                      "This state already exists.", current=db_state)
        db_state.name = state_in.name
        db.commit()
        db.refresh(db_state)
    return db_state

def delete_state(db: Session, state_id: int):
    db_state = get_state(db, state_id)
    if db_state:
        db.delete(db_state)
        db.commit()
        return True
    return False
