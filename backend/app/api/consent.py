from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.entities import AuditLog, CookiePreference, User

router = APIRouter(tags=["Privacy and consent"])

POLICY_VERSION = "1.0"


class PreferenceUpdate(BaseModel):
    functional: bool = False
    analytics: bool = False
    marketing: bool = False


def preference_response(row: CookiePreference | None) -> dict:
    return {
        "essential": True,
        "functional": row.functional if row else False,
        "analytics": row.analytics if row else False,
        "marketing": row.marketing if row else False,
        "policy_version": row.policy_version if row else POLICY_VERSION,
        "updated_at": row.updated_at.isoformat() if row else None,
    }


@router.get("/preferences")
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.query(CookiePreference).filter(CookiePreference.user_id == user.id).first()
    return preference_response(row)


@router.put("/preferences")
def update_preferences(
    payload: PreferenceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(CookiePreference).filter(CookiePreference.user_id == user.id).first()
    if not row:
        row = CookiePreference(user_id=user.id)
        db.add(row)
    row.essential = True
    row.functional = payload.functional
    row.analytics = payload.analytics
    row.marketing = payload.marketing
    row.policy_version = POLICY_VERSION
    row.updated_at = datetime.now(timezone.utc)
    db.add(AuditLog(
        college_id=user.college_id,
        user_id=user.id,
        action="COOKIE_PREFERENCES_UPDATED",
        details=f"functional={row.functional},analytics={row.analytics},marketing={row.marketing}",
    ))
    db.commit()
    db.refresh(row)
    return preference_response(row)
