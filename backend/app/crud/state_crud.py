from app.crud.guards import ensure_unused
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.state import State
from app.schemas.state import StateCreate, StateUpdate

def get_state(db: Session, state_id: int):
    return db.query(State).filter(State.id == state_id).first()

def get_states(db: Session, skip: int = 0, limit: int = 5000):
    return db.query(State).order_by(State.name.asc()).offset(skip).limit(limit).all()

def create_state(db: Session, state_in: StateCreate):
    clean_name = state_in.name.strip()
    existing = db.query(State).filter(func.lower(func.trim(State.name)) == clean_name.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"State '{clean_name}' already exists")
    db_state = State(
        name=clean_name,
        is_union_territory=bool(state_in.is_union_territory) if state_in.is_union_territory is not None else False,
        lgd_code=state_in.lgd_code,
    )
    db.add(db_state)
    db.commit()
    db.refresh(db_state)
    return db_state

def update_state(db: Session, state_id: int, state_in: StateUpdate):
    db_state = get_state(db, state_id)
    if db_state:
        if state_in.name is not None:
            db_state.name = state_in.name.strip()
        if state_in.is_union_territory is not None:
            db_state.is_union_territory = state_in.is_union_territory
        if state_in.lgd_code is not None:
            db_state.lgd_code = state_in.lgd_code
        db.commit()
        db.refresh(db_state)
    return db_state

def delete_state(db: Session, state_id: int):
    ensure_unused(db, "state", [state_id])
    db_state = get_state(db, state_id)
    if db_state:
        db.delete(db_state)
        db.commit()
        return True
    return False
