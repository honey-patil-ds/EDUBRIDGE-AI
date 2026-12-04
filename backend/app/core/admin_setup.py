from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.entities import AuditLog, Role, User


def create_initial_admin(db: Session, name: str, email: str, password: str) -> User:
    if db.query(User).filter(User.role == Role.ADMIN).first():
        raise RuntimeError("An administrator already exists")

    normalized_name = name.strip()
    normalized_email = email.strip().lower()
    if not normalized_name:
        raise ValueError("Administrator name is required")
    if "@" not in normalized_email:
        raise ValueError("Administrator email must be valid")
    if len(password) < 14:
        raise ValueError("Administrator password must be at least 14 characters")
    if db.query(User).filter(User.email == normalized_email).first():
        raise RuntimeError("Administrator email already belongs to another account")

    administrator = User(
        name=normalized_name,
        email=normalized_email,
        password_hash=hash_password(password),
        role=Role.ADMIN,
        college_id=None,
        is_active=True,
    )
    db.add(administrator)
    db.flush()
    db.add(AuditLog(
        user_id=administrator.id,
        action="INITIAL_ADMIN_CREATED",
        details="Administrator provisioned during trusted bootstrap",
    ))
    db.commit()
    return administrator
