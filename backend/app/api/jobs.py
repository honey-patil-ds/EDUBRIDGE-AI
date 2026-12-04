import ast
import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.core.database import get_db
from app.models.entities import (
    Application, AuditLog, Company, Job, Skill, StudentProfile, StudentSkill,
    User, VerificationStatus,
)

router = APIRouter(tags=["Jobs"])


def parse_required_skills(value: str) -> list[str]:
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        parsed = ast.literal_eval(value)
    if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
        raise ValueError("Stored job skill requirements are invalid")
    return parsed


class JobCreate(BaseModel):
    company_id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    location: str = Field(default="Remote", max_length=200)
    description: str = Field(default="", max_length=10000)
    package_lpa: float = Field(default=0.0, ge=0, le=1000)
    minimum_cgpa: float = Field(default=0.0, ge=0, le=10)
    required_skills: list[str] = Field(default_factory=list, max_length=50)


@router.post("/jobs")
def create_job(payload: JobCreate, user: User = Depends(require_roles("recruiter")), db: Session = Depends(get_db)):
    if not user.college_id:
        raise HTTPException(status_code=403, detail="Recruiter must belong to a college")
    company = db.get(Company, payload.company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    job = Job(
        college_id=user.college_id,
        company_id=payload.company_id,
        recruiter_id=user.id,
        title=payload.title,
        location=payload.location,
        description=payload.description,
        package_lpa=payload.package_lpa,
        minimum_cgpa=payload.minimum_cgpa,
        required_skills=json.dumps(payload.required_skills),
    )
    db.add(job)
    db.add(AuditLog(
        college_id=user.college_id,
        user_id=user.id,
        action="JOB_POSTED",
        details=payload.title.strip(),
    ))
    db.commit()
    db.refresh(job)
    return job_response(job, db)


@router.get("/companies")
def list_companies(_user: User = Depends(require_roles("recruiter")), db: Session = Depends(get_db)):
    return [{
        "id": company.id,
        "name": company.name,
        "sector": company.sector,
    } for company in db.query(Company).order_by(Company.name.asc()).all()]


@router.get("/jobs")
def list_jobs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role.value != "admin" and not user.college_id:
        raise HTTPException(status_code=403, detail="Institution membership is required")
    query = db.query(Job)
    if user.college_id:
        query = query.filter(Job.college_id == user.college_id)
    if user.role.value == "student":
        query = query.filter(Job.status == "Open")
    if user.role.value == "recruiter":
        query = query.filter(Job.recruiter_id == user.id)
    jobs = query.order_by(Job.created_at.desc()).all()
    return [job_response(job, db) for job in jobs]


@router.get("/jobs/my-applications")
def my_applications(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    rows = db.query(Application, Job).join(Job, Application.job_id == Job.id).filter(
        Application.student_id == user.id,
        Application.college_id == user.college_id,
        Job.college_id == user.college_id,
    ).order_by(Application.applied_at.desc()).all()
    result = []
    for application, job in rows:
        company = db.get(Company, job.company_id)
        result.append({
            "id": application.id,
            "job_id": job.id,
            "job_title": job.title,
            "company": company.name if company else "Unknown company",
            "status": application.status,
            "applied_at": application.applied_at.isoformat(),
        })
    return result


@router.get("/jobs/{job_id}")
def get_job(job_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if (
        not job
        or job.college_id != user.college_id
        or (user.role.value == "recruiter" and job.recruiter_id != user.id)
    ):
        raise HTTPException(status_code=404, detail="Job not found")
    return job_response(job, db)


def job_response(job: Job, db: Session) -> dict:
    company = db.get(Company, job.company_id)
    return {
        "id": job.id,
        "title": job.title,
        "location": job.location,
        "description": job.description,
        "package_lpa": job.package_lpa,
        "minimum_cgpa": job.minimum_cgpa,
        "required_skills": parse_required_skills(job.required_skills),
        "status": job.status,
        "company": company.name if company else "Unknown company",
    }


@router.get("/jobs/{job_id}/candidates")
def candidates(job_id: str, user: User = Depends(require_roles("recruiter", "tpo")), db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job or job.college_id != user.college_id:
        raise HTTPException(status_code=404, detail="Job not found")
    if user.role.value == "recruiter" and job.recruiter_id != user.id:
        raise HTTPException(status_code=404, detail="Job not found")
    required = parse_required_skills(job.required_skills)
    applications = db.query(Application).filter(
        Application.job_id == job_id,
        Application.college_id == job.college_id,
    ).all()
    candidates = []
    student_ids = [application.student_id for application in applications]
    application_by_student = {application.student_id: application for application in applications}
    for student_id in student_ids:
        student = db.get(User, student_id)
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == student_id).first()
        if not student or not profile:
            continue
        owned = {
            skill.name for student_skill, skill in db.query(StudentSkill, Skill).join(
                Skill, StudentSkill.skill_id == Skill.id
            ).filter(
                StudentSkill.student_id == student_id,
                StudentSkill.college_id == job.college_id,
                StudentSkill.status == VerificationStatus.VERIFIED,
            ).all()
        }
        matched = [name for name in required if name in owned]
        missing = [name for name in required if name not in owned]
        percentage = round((len(matched) / len(required) * 80 + (20 if profile.cgpa >= job.minimum_cgpa else 0)) if required else 100)
        candidates.append({
            "id": student.id,
            "application_id": application_by_student[student_id].id,
            "application_status": application_by_student[student_id].status,
            "name": student.name,
            "cgpa": profile.cgpa,
            "match_percentage": percentage,
            "matched_skills": matched,
            "missing_skills": missing,
            "eligible": profile.cgpa >= job.minimum_cgpa,
        })
    return sorted(candidates, key=lambda row: row["match_percentage"], reverse=True)


@router.post("/jobs/{job_id}/apply")
def apply_job(job_id: str, user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job or job.college_id != user.college_id:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != "Open":
        raise HTTPException(status_code=409, detail="This opportunity is not open for applications")
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if not profile:
        raise HTTPException(status_code=409, detail="Complete your student profile before applying")
    if profile.cgpa < job.minimum_cgpa:
        raise HTTPException(status_code=403, detail="You do not meet the published academic eligibility criteria")
    existing = db.query(Application).filter(Application.job_id == job_id, Application.student_id == user.id).first()
    if existing:
        return {"id": existing.id, "status": existing.status}
    required = parse_required_skills(job.required_skills)
    verified = {
        skill.name for student_skill, skill in db.query(StudentSkill, Skill).join(
            Skill, StudentSkill.skill_id == Skill.id
        ).filter(
            StudentSkill.student_id == user.id,
            StudentSkill.college_id == user.college_id,
            StudentSkill.status == VerificationStatus.VERIFIED,
        ).all()
    }
    matched = [name for name in required if name in verified]
    percentage = round((len(matched) / len(required) * 80 + 20) if required else 100)
    reasons = [
        f"{len(matched)} of {len(required)} required skills verified",
        "Published academic eligibility criteria met",
    ]
    application = Application(
        college_id=user.college_id,
        job_id=job_id,
        student_id=user.id,
        match_percentage=percentage,
        status="Applied",
        match_reasons=json.dumps(reasons),
    )
    db.add(application)
    db.add(AuditLog(
        college_id=user.college_id,
        user_id=user.id,
        action="PLACEMENT_APPLICATION_SUBMITTED",
        details=job_id,
    ))
    db.commit()
    db.refresh(application)
    return {"id": application.id, "status": application.status}
