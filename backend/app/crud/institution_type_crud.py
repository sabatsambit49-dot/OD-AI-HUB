from app.crud.guards import ensure_unused
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.institution_type import InstitutionType
from app.schemas.institution_type import InstitutionTypeCreate, InstitutionTypeUpdate

def get_institution_type(db: Session, type_id: int):
    return db.query(InstitutionType).filter(InstitutionType.id == type_id).first()

def get_institution_types(db: Session, skip: int = 0, limit: int = 5000):
    return db.query(InstitutionType).order_by(InstitutionType.name.asc()).offset(skip).limit(limit).all()

def create_institution_type(db: Session, type_in: InstitutionTypeCreate):
    clean_name = type_in.name.strip()
    existing = db.query(InstitutionType).filter(func.lower(func.trim(InstitutionType.name)) == clean_name.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Institution type '{clean_name}' already exists")
    db_type = InstitutionType(
        name=clean_name,
        category=type_in.category,
        regulatory_body=type_in.regulatory_body,
    )
    db.add(db_type)
    db.commit()
    db.refresh(db_type)
    return db_type

def update_institution_type(db: Session, type_id: int, type_in: InstitutionTypeUpdate):
    db_type = get_institution_type(db, type_id)
    if db_type:
        if type_in.name is not None:
            clash = db.query(InstitutionType).filter(
                InstitutionType.id != type_id,
                func.lower(func.trim(InstitutionType.name)) == type_in.name.strip().lower(),
            ).first()
            if clash:
                raise HTTPException(status_code=409, detail=f"Institution type '{type_in.name.strip()}' already exists")
            db_type.name = type_in.name.strip()
        if type_in.category is not None:
            db_type.category = type_in.category
        if type_in.regulatory_body is not None:
            db_type.regulatory_body = type_in.regulatory_body
        db.commit()
        db.refresh(db_type)
    return db_type

def delete_institution_type(db: Session, type_id: int):
    ensure_unused(db, "institution type", [type_id])
    db_type = get_institution_type(db, type_id)
    if db_type:
        db.delete(db_type)
        db.commit()
        return True
    return False
