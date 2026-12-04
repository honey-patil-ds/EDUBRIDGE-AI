import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.api.jobs import parse_required_skills
from app.core.database import get_db
from app.models.entities import Job, LearningPath, Skill, StudentProfile, StudentSkill, User, VerificationStatus

router = APIRouter(tags=["AI"])

ROLE_SKILLS = {
    "Data Analyst": ["Python", "SQL", "Excel", "Statistics", "Power BI", "Data Visualization"],
    "Data Scientist": ["Python", "SQL", "Statistics", "Machine Learning", "Data Visualization"],
    "Full-Stack Developer": ["JavaScript", "React", "Node.js", "SQL", "Git"],
    "Backend Developer": ["Python", "SQL", "Node.js", "Git", "Cloud Computing"],
    "Frontend Developer": ["JavaScript", "React", "TypeScript", "Git"],
    "AI/ML Engineer": ["Python", "Machine Learning", "Statistics", "SQL", "Data Analysis"],
}


class GapRequest(BaseModel):
    target_role: str = Field(min_length=1, max_length=100)


@router.post("/skill-gap")
def skill_gap(payload: GapRequest, user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    required = ROLE_SKILLS.get(payload.target_role)
    if not required:
        raise HTTPException(status_code=422, detail="Unsupported target role")
    owned = {
        skill.name: student_skill
        for student_skill, skill in db.query(StudentSkill, Skill).join(Skill, StudentSkill.skill_id == Skill.id).filter(
            StudentSkill.student_id == user.id,
            StudentSkill.college_id == user.college_id,
        ).all()
    }
    matched = [name for name in required if name in owned and owned[name].status == VerificationStatus.VERIFIED]
    missing = [name for name in required if name not in matched]
    weak = [name for name in required if name in matched and owned[name].level < 3]
    unverified = [
        name for name in required
        if name in owned and owned[name].status != VerificationStatus.VERIFIED
    ]
    return {
        "target_role": payload.target_role,
        "matching_skills": matched,
        "missing_skills": missing,
        "weak_skills": weak,
        "unverified_skills": unverified,
        "estimated_weeks": max(2, len(missing) * 2),
        "disclaimer": "This is an explainable readiness estimate, not a guarantee of placement.",
    }


@router.post("/learning-path")
def learning_path(payload: GapRequest, user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    required = ROLE_SKILLS.get(payload.target_role)
    if not required:
        raise HTTPException(status_code=422, detail="Unsupported target role")
    verified = {
        skill.name for student_skill, skill in db.query(StudentSkill, Skill).join(
            Skill, StudentSkill.skill_id == Skill.id
        ).filter(
            StudentSkill.student_id == user.id,
            StudentSkill.college_id == user.college_id,
            StudentSkill.status == VerificationStatus.VERIFIED,
        ).all()
    }
    missing = [name for name in required if name not in verified]
    roadmap = [{
        "module": f"{index + 1}. {name}",
        "tasks": [f"Complete a guided {name} lesson", f"Build a focused {name} exercise"],
        "project": f"{name} evidence project",
        "assessment": f"{name} practical assessment",
        "estimated_hours": 8,
    } for index, name in enumerate(missing)]
    row = LearningPath(
        college_id=user.college_id,
        student_id=user.id,
        target_role=payload.target_role,
        progress=0,
        roadmap=json.dumps(roadmap),
    )
    db.add(row)
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if profile:
        profile.target_role = payload.target_role
    db.commit()
    return {"target_role": payload.target_role, "roadmap": roadmap}


class MatchRequest(BaseModel):
    job_id: str = Field(min_length=1, max_length=100)


@router.post("/job-match")
def job_match(payload: MatchRequest, user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    job = db.get(Job, payload.job_id)
    if not job or job.college_id != user.college_id or job.status != "Open":
        raise HTTPException(status_code=404, detail="Job not found")
    required = parse_required_skills(job.required_skills)
    owned_names = {
        skill.name for student_skill, skill in db.query(StudentSkill, Skill).join(
            Skill, StudentSkill.skill_id == Skill.id
        ).filter(
            StudentSkill.student_id == user.id,
            StudentSkill.college_id == user.college_id,
            StudentSkill.status == VerificationStatus.VERIFIED,
        ).all()
    }
    matched = [name for name in required if name in owned_names]
    missing = [name for name in required if name not in owned_names]
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    skill_score = len(matched) / len(required) if required else 1
    eligible = bool(profile and profile.cgpa >= job.minimum_cgpa)
    percentage = round(min(100, skill_score * 70 + (10 if eligible else 0) + len(matched)))
    return {
        "job_id": job.id,
        "match_percentage": percentage,
        "eligible": eligible,
        "matching_skills": matched,
        "missing_skills": missing,
        "reasons": [
            f"{len(matched)} of {len(required)} required skills demonstrated",
            "Academic eligibility met" if eligible else f"CGPA below {job.minimum_cgpa}",
        ],
        "disclaimer": "Human T&P approval is required; this score is advisory.",
    }
