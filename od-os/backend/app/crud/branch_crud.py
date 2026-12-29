from app.crud.unique import ensure_unique
from app.utils.pagination import page_of
from typing import Optional
from sqlalchemy.orm import Session
from app.crud import district_scope
from app.models.branch import Branch
from app.models.course import Course
from app.schemas.branch import BranchCreate, BranchUpdate

def get_branch(db: Session, branch_id: int):
    return db.query(Branch).filter(Branch.id == branch_id).first()

def get_branches(db: Session, course_id: Optional[int] = None, skip: int = 0, limit: int = 100, district_id: Optional[int] = None, institution_id: Optional[int] = None, response=None):
    query = db.query(Branch)
    if course_id:
        query = query.filter(Branch.course_id == course_id)
    if district_id:
        query = query.filter(Branch.id.in_(district_scope.branch_ids(district_id)))
    if institution_id:
        query = query.join(Course, Branch.course_id == Course.id).filter(Course.institution_id == institution_id)
    return page_of(query.order_by(Branch.id), response, skip, limit)

def create_branch(db: Session, branch_in: BranchCreate):
    ensure_unique(db, Branch, {"name": branch_in.name, "course_id": branch_in.course_id},
                  "This course already has that branch.")
    db_branch = Branch(
        name=branch_in.name,
        course_id=branch_in.course_id
    )
    db.add(db_branch)
    db.commit()
    db.refresh(db_branch)
    return db_branch

def update_branch(db: Session, branch_id: int, branch_in: BranchUpdate):
    db_branch = get_branch(db, branch_id)
    if db_branch:
        ensure_unique(db, Branch, {"name": branch_in.name if getattr(branch_in, "name", None) is not None else db_branch.name, "course_id": branch_in.course_id if getattr(branch_in, "course_id", None) is not None else db_branch.course_id},
                      "This course already has that branch.", current=db_branch)
        if branch_in.name is not None:
            db_branch.name = branch_in.name
        if branch_in.course_id is not None:
            db_branch.course_id = branch_in.course_id
        db.commit()
        db.refresh(db_branch)
    return db_branch

def delete_branch(db: Session, branch_id: int):
    db_branch = get_branch(db, branch_id)
    if db_branch:
        db.delete(db_branch)
        db.commit()
        return True
    return False
