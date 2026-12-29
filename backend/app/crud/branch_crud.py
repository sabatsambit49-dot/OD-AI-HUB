from typing import Optional
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.branch import Branch
from app.models.institution_program import InstitutionProgram
from app.schemas.branch import BranchCreate, BranchUpdate


def _mirror_to_programs(db: Session, branch: Branch, new_name: Optional[str]):
    link_id = branch.course.institution_course_id if branch.course else None
    if link_id:
        db.query(InstitutionProgram).filter(
            InstitutionProgram.institution_course_id == link_id,
            func.lower(func.trim(InstitutionProgram.branch_specialization)) == branch.name.strip().lower(),
        ).update({"branch_specialization": new_name}, synchronize_session=False)


def get_branch(db: Session, branch_id: int):
    return db.query(Branch).filter(Branch.id == branch_id).first()


def get_branches(db: Session, course_id: Optional[int] = None, skip: int = 0, limit: int = 5000):
    query = db.query(Branch)
    if course_id:
        query = query.filter(Branch.course_id == course_id)
    return query.offset(skip).limit(limit).all()


def create_branch(db: Session, branch_in: BranchCreate):
    clean_name = branch_in.name.strip()
    dup = (
        db.query(Branch)
        .filter(
            Branch.course_id == branch_in.course_id,
            func.lower(func.trim(Branch.name)) == clean_name.lower(),
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Branch '{clean_name}' already exists in this course")
    db_branch = Branch(
        name=clean_name,
        course_id=branch_in.course_id,
    )
    db.add(db_branch)
    db.commit()
    db.refresh(db_branch)
    return db_branch


def update_branch(db: Session, branch_id: int, branch_in: BranchUpdate):
    db_branch = get_branch(db, branch_id)
    if db_branch:
        next_name = branch_in.name.strip() if branch_in.name is not None else db_branch.name
        next_course = branch_in.course_id if branch_in.course_id is not None else db_branch.course_id
        dup = (
            db.query(Branch)
            .filter(
                Branch.id != branch_id,
                Branch.course_id == next_course,
                func.lower(func.trim(Branch.name)) == next_name.lower(),
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail=f"Branch '{next_name}' already exists in this course")
        _mirror_to_programs(db, db_branch, next_name)
        db_branch.name = next_name
        db_branch.course_id = next_course
        db.commit()
        db.refresh(db_branch)
    return db_branch


def delete_branch(db: Session, branch_id: int):
    db_branch = get_branch(db, branch_id)
    if db_branch:
        _mirror_to_programs(db, db_branch, None)
        db.delete(db_branch)
        db.commit()
        return True
    return False
