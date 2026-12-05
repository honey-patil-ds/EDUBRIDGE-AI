import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, hash_invitation_token, hash_password, verify_password
from app.api.dependencies import get_current_user
from app.core.config import settings
from app.models.entities import AuditLog, AuthSession, College, Role, StaffInvitation, StudentProfile, User

router = APIRouter(tags=["Authentication"])


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    college_code: str = Field(min_length=2, max_length=20)


class StaffInvitationAccept(BaseModel):
    token: str = Field(min_length=32, max_length=128)
    password: str = Field(min_length=14, max_length=128)


@router.post("/login")
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token_id = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    token = create_access_token(user.id, user.role.value, user.college_id, token_id)
    db.add(AuthSession(user_id=user.id, token_id=token_id, expires_at=expires_at))
    db.commit()
    csrf_token = secrets.token_urlsafe(32)
    response.set_cookie(
        key="edubridge_access",
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    response.set_cookie(
        key="edubridge_csrf",
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    return {
        "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role.value, "college_id": user.college_id},
        "csrf_token": csrf_token,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
    college = db.query(College).filter(College.code == payload.college_code.strip().upper()).first()
    if not college:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution code not found")
    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role=Role.STUDENT,
        college_id=college.id,
        is_active=False,
    )
    db.add(user)
    db.flush()
    db.add(StudentProfile(user_id=user.id, college_id=college.id, target_role=None))
    db.add(AuditLog(
        college_id=college.id,
        user_id=user.id,
        action="STUDENT_ENROLLMENT_REQUESTED",
        details="New student account awaits institution approval",
    ))
    db.commit()
    db.refresh(user)
    return {"id": user.id, "status": "pending_institution_approval"}


@router.post("/invitations/accept", status_code=status.HTTP_201_CREATED)
def accept_staff_invitation(payload: StaffInvitationAccept, db: Session = Depends(get_db)):
    invitation = db.query(StaffInvitation).filter(
        StaffInvitation.token_hash == hash_invitation_token(payload.token)
    ).with_for_update().first()
    if not invitation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation is invalid or no longer available")
    if invitation.accepted_at or invitation.revoked_at:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Invitation has already been used or revoked")

    now = datetime.now(timezone.utc)
    expires_at = invitation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Invitation has expired")
    if db.query(User).filter(User.email == invitation.email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account already uses this email")

    college = db.get(College, invitation.college_id)
    if not college:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Invitation institution is no longer available")
    user = User(
        name=invitation.name,
        email=invitation.email,
        password_hash=hash_password(payload.password),
        role=Role.TPO,
        college_id=invitation.college_id,
        is_active=True,
    )
    invitation.accepted_at = now
    try:
        db.add(user)
        db.flush()
        db.add(AuditLog(
            college_id=invitation.college_id,
            user_id=user.id,
            action="STAFF_INVITATION_ACCEPTED",
            details=f"{invitation.email} · T&P officer",
        ))
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account already uses this email") from error
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role.value,
        "college_name": college.name,
        "status": "accepted",
    }


@router.get("/me")
def me(request: Request, user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role.value,
        "college_id": user.college_id,
        "csrf_token": request.cookies.get("edubridge_csrf", ""),
    }


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session_id = getattr(request.state, "auth_session_id", None)
    if session_id:
        row = db.query(AuthSession).filter(
            AuthSession.token_id == session_id,
            AuthSession.revoked_at.is_(None),
        ).first()
        if row:
            row.revoked_at = datetime.now(timezone.utc)
            db.commit()
    response.delete_cookie("edubridge_access", path="/")
    response.delete_cookie("edubridge_csrf", path="/")
    return {"status": "logged_out"}
