from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.database import get_db
from app.models.entities import (
    Application, AuditLog, Company, Interview, Job, LearningPath, PlacementDrive,
    Role, Shortlist, StudentSkill, User, VerificationStatus,
)

router = APIRouter(tags=["Placement"])


class DriveCreate(BaseModel):
    company_id: str = Field(min_length=1, max_length=100)
    job_id: str | None = None
    title: str = Field(min_length=1, max_length=200)
    starts_at: datetime
    ends_at: datetime

    @model_validator(mode="after")
    def validate_time_range(self):
        if self.starts_at.tzinfo is None or self.ends_at.tzinfo is None:
            raise ValueError("Drive times must include a timezone")
        if self.ends_at <= self.starts_at:
            raise ValueError("Drive end must be after its start")
        return self


class ShortlistCreate(BaseModel):
    job_id: str = Field(min_length=1, max_length=100)


class ApprovalRequest(BaseModel):
    shortlist_id: str = Field(min_length=1, max_length=100)
    decision: Literal["Approved", "Rejected"]
    reason: str = Field(min_length=3, max_length=1000)


class InterviewCreate(BaseModel):
    application_id: str = Field(min_length=1, max_length=100)
    scheduled_at: datetime
    mode: Literal["Online", "In-person"] = "Online"
    meeting_link: HttpUrl | None = None

    @model_validator(mode="after")
    def validate_time(self):
        if self.scheduled_at.tzinfo is None:
            raise ValueError("Interview time must include a timezone")
        return self


@router.get("/drives")
def list_drives(user: User = Depends(require_roles("tpo")), db: Session = Depends(get_db)):
    rows = db.query(PlacementDrive, Company).join(
        Company, PlacementDrive.company_id == Company.id
    ).filter(
        PlacementDrive.college_id == user.college_id
    ).order_by(PlacementDrive.starts_at.asc()).all()
    return [{
        "id": drive.id,
        "title": drive.title,
        "company": company.name,
        "job_id": drive.job_id,
        "starts_at": drive.starts_at.isoformat(),
        "ends_at": drive.ends_at.isoformat(),
        "status": drive.status,
    } for drive, company in rows]


@router.post("/drives")
def create_drive(payload: DriveCreate, user: User = Depends(require_roles("tpo")), db: Session = Depends(get_db)):
    company = db.get(Company, payload.company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    if payload.job_id:
        job = db.query(Job).filter(
            Job.id == payload.job_id,
            Job.college_id == user.college_id,
        ).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        if job.company_id != company.id:
            raise HTTPException(status_code=422, detail="Drive company must match the selected job")
    drive = PlacementDrive(
        college_id=user.college_id,
        created_by=user.id,
        company_id=company.id,
        job_id=payload.job_id,
        title=payload.title.strip(),
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
    )
    db.add(drive)
    db.add(AuditLog(college_id=user.college_id, user_id=user.id, action="PLACEMENT_DRIVE_CREATED", details=drive.title))
    db.commit()
    db.refresh(drive)
    return {"id": drive.id, "title": drive.title, "status": drive.status}


@router.post("/shortlists")
def create_shortlist(payload: ShortlistCreate, user: User = Depends(require_roles("tpo")), db: Session = Depends(get_db)):
    job = db.query(Job).filter(
        Job.id == payload.job_id,
        Job.college_id == user.college_id,
    ).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    applications = db.query(Application).filter(
        Application.job_id == job.id,
        Application.college_id == user.college_id,
        Application.status == "Applied",
    ).all()
    if not applications:
        raise HTTPException(status_code=404, detail="No pending applications found for this job")
    created = []
    for application in applications:
        existing = db.query(Shortlist).filter(Shortlist.application_id == application.id).first()
        if existing:
            continue
        row = Shortlist(
            college_id=user.college_id,
            job_id=application.job_id,
            application_id=application.id,
            recommendation="Recommended",
            approval_status="Pending",
        )
        db.add(row)
        db.add(AuditLog(college_id=user.college_id, user_id=user.id, action="SHORTLIST_GENERATED", details=application.id))
        created.append(row)
    db.commit()
    return {"created": len(created), "status": "Pending human review"}


@router.get("/shortlists")
def list_shortlists(user: User = Depends(require_roles("tpo")), db: Session = Depends(get_db)):
    rows = db.query(Shortlist, Application, Job, User).join(
        Application, Shortlist.application_id == Application.id
    ).join(Job, Shortlist.job_id == Job.id).join(
        User, Application.student_id == User.id
    ).filter(
        Shortlist.college_id == user.college_id,
    ).order_by(Shortlist.approval_status.asc(), Application.applied_at.desc()).limit(200).all()
    return [{
        "id": shortlist.id,
        "application_id": application.id,
        "student_name": student.name,
        "job_title": job.title,
        "recommendation": shortlist.recommendation,
        "approval_status": shortlist.approval_status,
        "match_reasons": application.match_reasons,
        "approved_at": shortlist.approved_at.isoformat() if shortlist.approved_at else None,
    } for shortlist, application, job, student in rows]


@router.post("/approvals")
def approve(payload: ApprovalRequest, user: User = Depends(require_roles("tpo")), db: Session = Depends(get_db)):
    row = db.query(Shortlist).filter(
        Shortlist.id == payload.shortlist_id,
        Shortlist.college_id == user.college_id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Shortlist not found")
    if row.approval_status != "Pending":
        raise HTTPException(status_code=409, detail="Shortlist has already been reviewed")
    decision = payload.decision
    row.approval_status = decision
    row.approved_by = user.id
    row.approved_at = datetime.now().astimezone()
    db.add(AuditLog(
        college_id=user.college_id,
        user_id=user.id,
        action=f"SHORTLIST_{decision.upper()}",
        details=f"{row.id}: {payload.reason.strip()}",
    ))
    application = db.get(Application, row.application_id)
    if application:
        application.status = "Shortlisted" if decision == "Approved" else "Rejected"
    db.commit()
    return {"shortlist_id": row.id, "approval_status": row.approval_status}


@router.get("/interviews")
def list_interviews(user: User = Depends(require_roles("recruiter")), db: Session = Depends(get_db)):
    rows = db.query(Interview, Application, Job, User).join(
        Application, Interview.application_id == Application.id
    ).join(Job, Application.job_id == Job.id).join(
        User, Application.student_id == User.id
    ).filter(
        Interview.recruiter_id == user.id,
        Interview.college_id == user.college_id,
    ).order_by(Interview.scheduled_at.asc()).all()
    return [{
        "id": interview.id,
        "application_id": application.id,
        "student_name": student.name,
        "job_title": job.title,
        "scheduled_at": interview.scheduled_at.isoformat(),
        "mode": interview.mode,
        "meeting_link": interview.meeting_link,
        "status": interview.status,
    } for interview, application, job, student in rows]


@router.post("/interviews")
def schedule_interview(payload: InterviewCreate, user: User = Depends(require_roles("recruiter")), db: Session = Depends(get_db)):
    application = db.query(Application).filter(
        Application.id == payload.application_id,
        Application.college_id == user.college_id,
    ).first()
    job = db.get(Job, application.job_id) if application else None
    if not application or not job or job.recruiter_id != user.id:
        raise HTTPException(status_code=404, detail="Candidate application not found")
    if application.status != "Shortlisted":
        raise HTTPException(status_code=409, detail="Only human-approved shortlisted candidates can be scheduled")
    interview = Interview(
        college_id=user.college_id,
        application_id=application.id,
        recruiter_id=user.id,
        scheduled_at=payload.scheduled_at,
        mode=payload.mode,
        meeting_link=str(payload.meeting_link) if payload.meeting_link else None,
    )
    db.add(interview)
    db.add(AuditLog(college_id=user.college_id, user_id=user.id, action="INTERVIEW_SCHEDULED", details=application.id))
    db.commit()
    db.refresh(interview)
    return {"id": interview.id, "status": interview.status, "scheduled_at": interview.scheduled_at.isoformat()}


@router.get("/analytics")
def analytics(user: User = Depends(require_roles("tpo", "admin")), db: Session = Depends(get_db)):
    college_filter = user.college_id
    if user.role == Role.TPO and not college_filter:
        raise HTTPException(status_code=403, detail="Institution membership is required")
    job_query = db.query(Job)
    application_query = db.query(Application)
    student_query = db.query(User).filter(User.role == Role.STUDENT)
    if college_filter:
        job_query = job_query.filter(Job.college_id == college_filter)
        application_query = application_query.filter(Application.college_id == college_filter)
        student_query = student_query.filter(User.college_id == college_filter)
    jobs = job_query.filter(Job.status == "Open").count()
    applications = application_query.count()
    shortlisted = application_query.filter(Application.status == "Shortlisted").count()
    offers = application_query.filter(Application.status.in_(["Offered", "Hired", "Placed"])).count()
    students = student_query.count()
    skill_query = db.query(StudentSkill).join(User, StudentSkill.student_id == User.id)
    if college_filter:
        skill_query = skill_query.filter(StudentSkill.college_id == college_filter)
    total_skills = skill_query.count()
    verified_skills = skill_query.filter(StudentSkill.status == VerificationStatus.VERIFIED).count()
    learning_query = db.query(func.avg(LearningPath.progress))
    if college_filter:
        learning_query = learning_query.filter(LearningPath.college_id == college_filter)
    gap_closure = learning_query.scalar()
    return {
        "placement_rate": round(offers / students * 100, 1) if students else 0,
        "verified_skill_coverage": round(verified_skills / total_skills * 100, 1) if total_skills else 0,
        "skill_gap_closure_rate": round(gap_closure, 1) if gap_closure is not None else None,
        "shortlist_to_offer_ratio": round(offers / shortlisted * 100, 1) if shortlisted else None,
        "recruiter_engagement_score": None,
        "open_jobs": jobs,
        "applications": applications,
        "shortlisted": shortlisted,
        "students": students,
        "offers": offers,
    }
