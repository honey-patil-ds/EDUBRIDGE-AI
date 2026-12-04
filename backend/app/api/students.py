import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.database import get_db
from app.models.entities import (
    AuditLog, LearningPath, LearningPathTask, Skill, SkillEvidence, StudentProfile,
    StudentProject, StudentSkill, User, VerificationStatus,
)

router = APIRouter(tags=["Students"])


class ProfileUpdate(BaseModel):
    target_role: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=2000)


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    repository_url: HttpUrl | None = None
    demo_url: HttpUrl | None = None


class EvidenceCreate(BaseModel):
    skill_name: str = Field(min_length=1, max_length=100)
    evidence_type: str = Field(pattern="^(project|certificate|assessment|competition|mentor_attestation|other)$")
    title: str = Field(min_length=1, max_length=200)
    evidence_url: HttpUrl | None = None
    description: str = Field(default="", max_length=3000)
    project_id: str | None = None


class EvidenceVerification(BaseModel):
    decision: str = Field(pattern="^(Verified|Rejected)$")
    reason: str = Field(min_length=3, max_length=1000)


class SkillClaim(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    level: int = Field(default=1, ge=1, le=5)


class LearningTaskUpdate(BaseModel):
    path_id: str = Field(min_length=1, max_length=100)
    module: str = Field(min_length=1, max_length=200)
    task: str = Field(min_length=1, max_length=500)
    completed: bool


def learning_path_response(row: LearningPath, user: User, db: Session):
    roadmap = json.loads(row.roadmap)
    if not isinstance(roadmap, list):
        raise HTTPException(status_code=500, detail="Learning path data is invalid")

    valid_tasks = {
        (mission["module"], task)
        for mission in roadmap
        if isinstance(mission, dict) and isinstance(mission.get("module"), str)
        for task in mission.get("tasks", [])
        if isinstance(task, str)
    }
    completed_rows = db.query(LearningPathTask).filter(
        LearningPathTask.learning_path_id == row.id,
        LearningPathTask.student_id == user.id,
        LearningPathTask.college_id == user.college_id,
    ).all()
    completed = [
        {"module": item.module, "task": item.task}
        for item in completed_rows
        if (item.module, item.task) in valid_tasks
    ]
    progress = round(len(completed) * 100 / len(valid_tasks)) if valid_tasks else 0
    return {
        "id": row.id,
        "target_role": row.target_role,
        "progress": progress,
        "roadmap": roadmap,
        "completed_tasks": completed,
    }


@router.get("/profile")
def profile(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    row = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return {
        "id": row.id, "name": user.name, "email": user.email, "college_id": row.college_id,
        "department_id": row.department_id, "target_role": row.target_role, "cgpa": row.cgpa,
        "graduation_year": row.graduation_year, "readiness_score": row.readiness_score,
        "bio": row.bio, "github_connected": row.github_connected,
    }


@router.put("/profile")
def update_profile(payload: ProfileUpdate, user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    row = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Student profile not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.add(AuditLog(
        college_id=user.college_id,
        user_id=user.id,
        action="STUDENT_PROFILE_UPDATED",
        details="Student changed editable profile fields",
    ))
    db.commit()
    db.refresh(row)
    return {"id": row.id, "target_role": row.target_role, "cgpa": row.cgpa, "bio": row.bio}


@router.get("/projects")
def projects(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    rows = db.query(StudentProject).filter(
        StudentProject.student_id == user.id,
        StudentProject.college_id == user.college_id,
    ).order_by(StudentProject.created_at.desc()).all()
    return [{
        "id": row.id,
        "title": row.title,
        "description": row.description,
        "repository_url": row.repository_url,
        "demo_url": row.demo_url,
        "created_at": row.created_at.isoformat(),
    } for row in rows]


@router.post("/projects", status_code=201)
def create_project(
    payload: ProjectCreate,
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    row = StudentProject(
        student_id=user.id,
        college_id=user.college_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        repository_url=str(payload.repository_url) if payload.repository_url else None,
        demo_url=str(payload.demo_url) if payload.demo_url else None,
    )
    db.add(row)
    db.add(AuditLog(college_id=user.college_id, user_id=user.id, action="PROJECT_CREATED", details=row.title))
    db.commit()
    db.refresh(row)
    return {"id": row.id, "title": row.title, "created_at": row.created_at.isoformat()}


@router.get("/evidence")
def evidence(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    rows = db.query(SkillEvidence, Skill).join(
        Skill, SkillEvidence.skill_id == Skill.id
    ).filter(
        SkillEvidence.student_id == user.id,
        SkillEvidence.college_id == user.college_id,
    ).order_by(SkillEvidence.created_at.desc()).all()
    return [{
        "id": row.id,
        "skill": skill.name,
        "type": row.evidence_type,
        "title": row.title,
        "source": row.evidence_url,
        "description": row.description,
        "status": row.status,
        "verification_reason": row.verification_reason,
        "created_at": row.created_at.isoformat(),
    } for row, skill in rows]


@router.get("/evidence/review")
def evidence_review(user: User = Depends(require_roles("tpo")), db: Session = Depends(get_db)):
    rows = db.query(SkillEvidence, Skill, User).join(
        Skill, SkillEvidence.skill_id == Skill.id
    ).join(User, SkillEvidence.student_id == User.id).filter(
        SkillEvidence.college_id == user.college_id,
        SkillEvidence.status == "Evidence-linked",
    ).order_by(SkillEvidence.created_at.asc()).limit(200).all()
    return [{
        "id": item.id,
        "student_name": student.name,
        "skill": skill.name,
        "type": item.evidence_type,
        "title": item.title,
        "url": item.evidence_url,
        "description": item.description,
        "submitted_at": item.created_at.isoformat(),
    } for item, skill, student in rows]


@router.post("/evidence", status_code=201)
def add_evidence(
    payload: EvidenceCreate,
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    skill = db.query(Skill).filter(Skill.name == payload.skill_name.strip()).first()
    if not skill:
        raise HTTPException(status_code=404, detail="Add this skill to your profile before attaching evidence")
    project = None
    if payload.project_id:
        project = db.query(StudentProject).filter(
            StudentProject.id == payload.project_id,
            StudentProject.student_id == user.id,
            StudentProject.college_id == user.college_id,
        ).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
    student_skill = db.query(StudentSkill).filter(
        StudentSkill.student_id == user.id,
        StudentSkill.skill_id == skill.id,
        StudentSkill.college_id == user.college_id,
    ).first()
    if not student_skill:
        student_skill = StudentSkill(
            student_id=user.id,
            college_id=user.college_id,
            skill_id=skill.id,
            level=1,
            status=VerificationStatus.CLAIMED,
            confidence=0.25,
        )
        db.add(student_skill)
        db.flush()
    row = SkillEvidence(
        student_id=user.id,
        college_id=user.college_id,
        skill_id=skill.id,
        project_id=project.id if project else None,
        evidence_type=payload.evidence_type,
        title=payload.title.strip(),
        evidence_url=str(payload.evidence_url) if payload.evidence_url else None,
        description=payload.description.strip(),
        status="Evidence-linked",
    )
    if student_skill.status != VerificationStatus.VERIFIED:
        student_skill.status = VerificationStatus.EVIDENCE_LINKED
    student_skill.evidence_source = row.title
    db.add(row)
    db.add(AuditLog(college_id=user.college_id, user_id=user.id, action="SKILL_EVIDENCE_SUBMITTED", details=skill.name))
    db.commit()
    db.refresh(row)
    return {"id": row.id, "skill": skill.name, "status": row.status}


@router.post("/evidence/{evidence_id}/verification")
def verify_evidence(
    evidence_id: str,
    payload: EvidenceVerification,
    user: User = Depends(require_roles("tpo")),
    db: Session = Depends(get_db),
):
    row = db.query(SkillEvidence).filter(
        SkillEvidence.id == evidence_id,
        SkillEvidence.college_id == user.college_id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Evidence not found")
    if row.status != "Evidence-linked":
        raise HTTPException(status_code=409, detail="Evidence has already been reviewed")
    row.status = payload.decision
    row.verifier_id = user.id
    row.verification_reason = payload.reason.strip()
    row.verified_at = datetime.now(timezone.utc)
    skill_row = db.query(StudentSkill).filter(
        StudentSkill.student_id == row.student_id,
        StudentSkill.skill_id == row.skill_id,
        StudentSkill.college_id == user.college_id,
    ).first()
    if skill_row:
        if payload.decision == "Verified":
            skill_row.status = VerificationStatus.VERIFIED
            skill_row.confidence = max(skill_row.confidence, 0.9)
        else:
            remaining_evidence = db.query(SkillEvidence).filter(
                SkillEvidence.student_id == row.student_id,
                SkillEvidence.skill_id == row.skill_id,
                SkillEvidence.status == "Evidence-linked",
                SkillEvidence.id != row.id,
            ).count()
            if not remaining_evidence and skill_row.status == VerificationStatus.EVIDENCE_LINKED:
                skill_row.status = VerificationStatus.CLAIMED
    db.add(AuditLog(
        college_id=user.college_id,
        user_id=user.id,
        action=f"SKILL_EVIDENCE_{payload.decision.upper()}",
        details=f"{row.id}: {payload.reason.strip()}",
    ))
    db.commit()
    return {"id": row.id, "status": row.status, "verification_reason": row.verification_reason}


@router.post("/resume")
def upload_resume(_user: User = Depends(require_roles("student"))):
    raise HTTPException(
        status_code=503,
        detail="Resume upload is disabled until private object storage and malware scanning are configured",
    )


@router.get("/skills")
def skills(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    rows = db.query(StudentSkill, Skill).join(Skill, StudentSkill.skill_id == Skill.id).filter(
        StudentSkill.student_id == user.id,
        StudentSkill.college_id == user.college_id,
    ).all()
    return [{
        "name": skill.name,
        "category": skill.category,
        "level": student_skill.level,
        "status": student_skill.status.value,
        "confidence": round(student_skill.confidence, 2),
        "evidence_source": student_skill.evidence_source,
        "updated_at": student_skill.updated_at.isoformat(),
    } for student_skill, skill in rows]


@router.post("/skills")
def add_skill(
    payload: SkillClaim,
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    name = payload.name.strip()
    skill = db.query(Skill).filter(Skill.name == name).first()
    if not skill:
        skill = Skill(name=name)
        db.add(skill)
        db.flush()
    existing = db.query(StudentSkill).filter(
        StudentSkill.student_id == user.id,
        StudentSkill.skill_id == skill.id,
        StudentSkill.college_id == user.college_id,
    ).first()
    if existing:
        return {"name": name, "status": existing.status.value, "created": False}
    row = StudentSkill(
        student_id=user.id,
        college_id=user.college_id,
        skill_id=skill.id,
        level=payload.level,
        status=VerificationStatus.CLAIMED,
        confidence=0.5,
        evidence_source=None,
    )
    db.add(row)
    db.commit()
    return {"name": name, "status": row.status.value, "created": True}


@router.get("/learning-path")
def learning_path(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    row = db.query(LearningPath).filter(
        LearningPath.student_id == user.id,
        LearningPath.college_id == user.college_id,
    ).order_by(LearningPath.created_at.desc()).first()
    if not row:
        return {
            "id": None,
            "target_role": "No target role",
            "progress": 0,
            "roadmap": [],
            "completed_tasks": [],
        }
    return learning_path_response(row, user, db)


@router.put("/learning-path/tasks")
def update_learning_task(
    payload: LearningTaskUpdate,
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    row = db.query(LearningPath).filter(
        LearningPath.id == payload.path_id,
        LearningPath.student_id == user.id,
        LearningPath.college_id == user.college_id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Learning path not found")

    roadmap = json.loads(row.roadmap)
    module_name = payload.module.strip()
    task_name = payload.task.strip()
    mission = next(
        (item for item in roadmap if isinstance(item, dict) and item.get("module") == module_name),
        None,
    )
    if not mission or task_name not in mission.get("tasks", []):
        raise HTTPException(status_code=422, detail="Task does not belong to this learning path")

    completed_row = db.query(LearningPathTask).filter(
        LearningPathTask.learning_path_id == row.id,
        LearningPathTask.student_id == user.id,
        LearningPathTask.college_id == user.college_id,
        LearningPathTask.module == module_name,
        LearningPathTask.task == task_name,
    ).first()
    completed_count = db.query(LearningPathTask).filter(
        LearningPathTask.learning_path_id == row.id,
        LearningPathTask.student_id == user.id,
        LearningPathTask.college_id == user.college_id,
    ).count()
    changed = False
    if payload.completed and not completed_row:
        db.add(LearningPathTask(
            learning_path_id=row.id,
            college_id=user.college_id,
            student_id=user.id,
            module=module_name,
            task=task_name,
        ))
        changed = True
    elif not payload.completed and completed_row:
        db.delete(completed_row)
        changed = True

    if changed:
        completed_count += 1 if payload.completed else -1
        task_count = sum(
            len(item.get("tasks", []))
            for item in roadmap
            if isinstance(item, dict) and isinstance(item.get("tasks"), list)
        )
        row.progress = round(completed_count * 100 / task_count) if task_count else 0
        db.add(AuditLog(
            college_id=user.college_id,
            user_id=user.id,
            action="LEARNING_TASK_COMPLETED" if payload.completed else "LEARNING_TASK_REOPENED",
            details=f"{module_name}: {task_name}",
        ))
        db.commit()
        db.refresh(row)

    return learning_path_response(row, user, db)
