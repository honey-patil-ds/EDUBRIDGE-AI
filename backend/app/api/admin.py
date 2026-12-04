import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.database import get_db
from app.core.security import hash_invitation_token
from app.models.entities import AuditLog, College, Department, Role, StaffInvitation, User

router = APIRouter(tags=["Admin"])


class CollegeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=2, max_length=20, pattern="^[A-Za-z0-9_-]+$")

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Institution name must contain at least two characters")
        return value


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=2, max_length=20, pattern="^[A-Za-z0-9_-]+$")

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Department name must contain at least two characters")
        return value


class StaffInvitationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    college_id: str = Field(min_length=1)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Staff name must contain at least two characters")
        return value


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


@router.get("/colleges")
def colleges(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    rows = db.query(College).order_by(College.name.asc()).all()
    college_ids = [row.id for row in rows]
    if not college_ids:
        return []

    departments = db.query(Department).filter(
        Department.college_id.in_(college_ids)
    ).order_by(Department.name.asc()).all()
    departments_by_college: dict[str, list[Department]] = {college_id: [] for college_id in college_ids}
    for department in departments:
        departments_by_college[department.college_id].append(department)
    user_counts = dict(
        db.query(User.college_id, func.count(User.id))
        .filter(User.college_id.in_(college_ids))
        .group_by(User.college_id)
        .all()
    )

    return [{
        "id": row.id,
        "name": row.name,
        "code": row.code,
        "departments": len(departments_by_college[row.id]),
        "department_list": [{
            "id": department.id,
            "name": department.name,
            "code": department.code,
        } for department in departments_by_college[row.id]],
        "users": user_counts.get(row.id, 0),
    } for row in rows]


@router.post("/colleges")
def create_college(payload: CollegeCreate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    code = payload.code.upper()
    if db.query(College).filter(College.code == code).first():
        raise HTTPException(status_code=409, detail="Institution code already exists")
    row = College(name=payload.name, code=code)
    db.add(row)
    db.add(AuditLog(user_id=user.id, action="COLLEGE_CREATED", details=code))
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Institution code already exists") from error
    db.refresh(row)
    return {"id": row.id, "name": row.name, "code": row.code}


@router.post("/colleges/{college_id}/departments", status_code=201)
def create_department(
    college_id: str,
    payload: DepartmentCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    college = db.get(College, college_id)
    if not college:
        raise HTTPException(status_code=404, detail="Institution not found")
    code = payload.code.upper()
    if db.query(Department).filter(
        Department.college_id == college.id,
        Department.code == code,
    ).first():
        raise HTTPException(status_code=409, detail="Department code already exists for this institution")

    department = Department(college_id=college.id, name=payload.name, code=code)
    db.add(department)
    db.add(AuditLog(
        college_id=college.id,
        user_id=user.id,
        action="DEPARTMENT_CREATED",
        details=f"{college.code}:{code}",
    ))
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Department code already exists for this institution",
        ) from error
    db.refresh(department)
    return {"id": department.id, "name": department.name, "code": department.code}


@router.get("/invitations")
def staff_invitations(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    colleges_by_id = {college.id: college.name for college in db.query(College).all()}
    rows = db.query(StaffInvitation).order_by(StaffInvitation.created_at.desc()).limit(100).all()
    return [{
        "id": row.id,
        "name": row.name,
        "email": row.email,
        "college_id": row.college_id,
        "college_name": colleges_by_id.get(row.college_id, "Unknown institution"),
        "role": Role.TPO.value,
        "status": (
            "accepted" if row.accepted_at else
            "revoked" if row.revoked_at else
            "expired" if _as_utc(row.expires_at) <= now else
            "pending"
        ),
        "expires_at": row.expires_at.isoformat(),
        "created_at": row.created_at.isoformat(),
    } for row in rows]


@router.get("/users")
def admin_users(
    role: Role | None = None,
    college_id: str | None = None,
    search: str = Query(default="", max_length=200),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    query = db.query(User, College.name).outerjoin(College, User.college_id == College.id)
    if role:
        query = query.filter(User.role == role)
    if college_id:
        query = query.filter(User.college_id == college_id)
    if search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(or_(
            User.name.ilike(term),
            User.email.ilike(term),
            College.name.ilike(term),
        ))

    total = query.count()
    rows = query.order_by(User.created_at.desc(), User.id.asc()).offset(offset).limit(limit).all()
    return {
        "items": [{
            "id": account.id,
            "name": account.name,
            "email": account.email,
            "role": account.role.value,
            "college_id": account.college_id,
            "college_name": college_name,
            "is_active": account.is_active,
            "status": "active" if account.is_active else (
                "pending_approval" if account.role == Role.STUDENT else "disabled"
            ),
            "created_at": account.created_at.isoformat(),
        } for account, college_name in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/invitations", status_code=201)
def create_staff_invitation(
    payload: StaffInvitationCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    college = db.get(College, payload.college_id)
    if not college:
        raise HTTPException(status_code=404, detail="Institution not found")
    email = str(payload.email).strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account already uses this email")

    now = datetime.now(timezone.utc)
    existing = db.query(StaffInvitation).filter(
        StaffInvitation.email == email,
        StaffInvitation.accepted_at.is_(None),
        StaffInvitation.revoked_at.is_(None),
    ).all()
    if any(_as_utc(row.expires_at) > now for row in existing):
        raise HTTPException(status_code=409, detail="An active invitation already exists for this email")

    token = secrets.token_urlsafe(32)
    invitation = StaffInvitation(
        college_id=college.id,
        created_by=user.id,
        name=payload.name.strip(),
        email=email,
        token_hash=hash_invitation_token(token),
        expires_at=now + timedelta(hours=72),
    )
    db.add(invitation)
    db.flush()
    db.add(AuditLog(
        college_id=college.id,
        user_id=user.id,
        action="STAFF_INVITATION_CREATED",
        details=f"{email} · T&P officer",
    ))
    db.commit()
    db.refresh(invitation)
    return {
        "id": invitation.id,
        "name": invitation.name,
        "email": invitation.email,
        "college_id": college.id,
        "college_name": college.name,
        "role": Role.TPO.value,
        "status": "pending",
        "expires_at": invitation.expires_at.isoformat(),
        "created_at": invitation.created_at.isoformat(),
        "acceptance_path": f"/#invite={token}",
    }


@router.post("/invitations/{invitation_id}/revoke")
def revoke_staff_invitation(
    invitation_id: str,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    invitation = db.get(StaffInvitation, invitation_id)
    if not invitation:
        raise HTTPException(status_code=404, detail="Staff invitation not found")
    if invitation.accepted_at or invitation.revoked_at:
        raise HTTPException(status_code=409, detail="Only pending invitations can be revoked")
    if _as_utc(invitation.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(status_code=409, detail="Expired invitations cannot be revoked")

    invitation.revoked_at = datetime.now(timezone.utc)
    db.add(AuditLog(
        college_id=invitation.college_id,
        user_id=user.id,
        action="STAFF_INVITATION_REVOKED",
        details=invitation.email,
    ))
    db.commit()
    return {"id": invitation.id, "status": "revoked"}


@router.get("/enrollments")
def pending_enrollments(user: User = Depends(require_roles("admin", "tpo")), db: Session = Depends(get_db)):
    query = db.query(User).filter(User.role == Role.STUDENT, User.is_active.is_(False))
    if user.role == Role.TPO:
        if not user.college_id:
            raise HTTPException(status_code=403, detail="Institution membership is required")
        query = query.filter(User.college_id == user.college_id)
    colleges_by_id = {college.id: college.name for college in db.query(College).all()}
    return [{
        "id": row.id,
        "name": row.name,
        "email": row.email,
        "college_id": row.college_id,
        "college_name": colleges_by_id.get(row.college_id, "Unknown institution"),
        "requested_at": row.created_at.isoformat(),
    } for row in query.order_by(User.created_at.asc()).limit(100).all()]


@router.post("/enrollments/{user_id}/approve")
def approve_enrollment(
    user_id: str,
    user: User = Depends(require_roles("admin", "tpo")),
    db: Session = Depends(get_db),
):
    if user.role == Role.TPO and not user.college_id:
        raise HTTPException(status_code=403, detail="Institution membership is required")
    query = db.query(User).filter(
        User.id == user_id,
        User.role == Role.STUDENT,
        User.is_active.is_(False),
    )
    if user.role == Role.TPO:
        query = query.filter(User.college_id == user.college_id)
    enrollment = query.first()
    if not enrollment:
        raise HTTPException(status_code=404, detail="Pending student enrollment not found")
    enrollment.is_active = True
    db.add(AuditLog(
        college_id=enrollment.college_id,
        user_id=user.id,
        action="STUDENT_ENROLLMENT_APPROVED",
        details=enrollment.id,
    ))
    db.commit()
    return {"id": enrollment.id, "status": "approved"}


@router.get("/audit-logs")
def audit_logs(user: User = Depends(require_roles("admin", "tpo")), db: Session = Depends(get_db)):
    if user.role == Role.TPO and not user.college_id:
        raise HTTPException(status_code=403, detail="Institution membership is required")
    query = db.query(AuditLog).order_by(AuditLog.created_at.desc())
    if user.college_id:
        query = query.filter(AuditLog.college_id == user.college_id)
    return [{
        "id": row.id,
        "action": row.action,
        "details": row.details,
        "college_id": row.college_id,
        "user_id": row.user_id,
        "created_at": row.created_at.isoformat(),
    } for row in query.limit(100).all()]
