import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def uuid_str() -> str:
    return str(uuid.uuid4())


class Role(str, enum.Enum):
    STUDENT = "student"
    RECRUITER = "recruiter"
    TPO = "tpo"
    ADMIN = "admin"


class VerificationStatus(str, enum.Enum):
    CLAIMED = "Claimed"
    OBSERVED = "Observed"
    EVIDENCE_LINKED = "Evidence-linked"
    VERIFIED = "Verified"
    EXPIRED = "Expired"


class College(Base):
    __tablename__ = "colleges"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    users: Mapped[list["User"]] = relationship(back_populates="college")


class Department(Base):
    __tablename__ = "departments"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    __table_args__ = (UniqueConstraint("college_id", "code"),)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    college_id: Mapped[str | None] = mapped_column(ForeignKey("colleges.id"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[Role] = mapped_column(Enum(Role), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    college: Mapped[College | None] = relationship(back_populates="users")
    student_profile: Mapped["StudentProfile | None"] = relationship(back_populates="user", uselist=False)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_id: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StaffInvitation(Base):
    __tablename__ = "staff_invitations"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StudentProfile(Base):
    __tablename__ = "student_profiles"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"))
    target_role: Mapped[str | None] = mapped_column(String(100))
    cgpa: Mapped[float] = mapped_column(Float, default=0.0)
    graduation_year: Mapped[int] = mapped_column(Integer, default=2027)
    readiness_score: Mapped[int] = mapped_column(Integer, default=50)
    bio: Mapped[str | None] = mapped_column(Text)
    github_connected: Mapped[bool] = mapped_column(default=False)
    user: Mapped[User] = relationship(back_populates="student_profile")


class Skill(Base):
    __tablename__ = "skills"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    category: Mapped[str] = mapped_column(String(100), default="Technical")


class StudentSkill(Base):
    __tablename__ = "student_skills"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id"), index=True)
    level: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[VerificationStatus] = mapped_column(Enum(VerificationStatus), default=VerificationStatus.CLAIMED)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    evidence_source: Mapped[str | None] = mapped_column(String(200))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (UniqueConstraint("student_id", "skill_id"),)


class StudentProject(Base):
    __tablename__ = "student_projects"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    repository_url: Mapped[str | None] = mapped_column(String(500))
    demo_url: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SkillEvidence(Base):
    __tablename__ = "skill_evidence"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id"), index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("student_projects.id"))
    evidence_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    evidence_url: Mapped[str | None] = mapped_column(String(1000))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="Evidence-linked")
    verifier_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    verification_reason: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CookiePreference(Base):
    __tablename__ = "cookie_preferences"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    essential: Mapped[bool] = mapped_column(default=True)
    functional: Mapped[bool] = mapped_column(default=False)
    analytics: Mapped[bool] = mapped_column(default=False)
    marketing: Mapped[bool] = mapped_column(default=False)
    policy_version: Mapped[str] = mapped_column(String(40), default="1.0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Company(Base):
    __tablename__ = "companies"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    sector: Mapped[str] = mapped_column(String(100), default="Technology")


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"))
    recruiter_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(200), index=True)
    location: Mapped[str] = mapped_column(String(200), default="Remote")
    description: Mapped[str] = mapped_column(Text, default="")
    package_lpa: Mapped[float] = mapped_column(Float, default=0.0)
    minimum_cgpa: Mapped[float] = mapped_column(Float, default=0.0)
    required_skills: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(String(30), default="Open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Application(Base):
    __tablename__ = "job_applications"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    match_percentage: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Applied")
    match_reasons: Mapped[str] = mapped_column(Text, default="[]")
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (UniqueConstraint("job_id", "student_id"),)


class Shortlist(Base):
    __tablename__ = "shortlists"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    application_id: Mapped[str] = mapped_column(ForeignKey("job_applications.id"), unique=True)
    recommendation: Mapped[str] = mapped_column(String(30), default="Recommended")
    approval_status: Mapped[str] = mapped_column(String(30), default="Pending")
    approved_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PlacementDrive(Base):
    __tablename__ = "placement_drives"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"))
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Scheduled")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Interview(Base):
    __tablename__ = "interviews"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    application_id: Mapped[str] = mapped_column(ForeignKey("job_applications.id"), index=True)
    recruiter_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    mode: Mapped[str] = mapped_column(String(30), default="Online")
    meeting_link: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(30), default="Scheduled")
    feedback: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssessmentAttempt(Base):
    __tablename__ = "assessment_attempts"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    assessment_type: Mapped[str] = mapped_column(String(40), nullable=False)
    question_set: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_answers: Mapped[str | None] = mapped_column(Text)
    score: Mapped[int | None] = mapped_column(Integer)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LearningPath(Base):
    __tablename__ = "learning_paths"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    target_role: Mapped[str] = mapped_column(String(100))
    progress: Mapped[int] = mapped_column(Integer, default=0)
    roadmap: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LearningPathTask(Base):
    __tablename__ = "learning_path_tasks"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    learning_path_id: Mapped[str] = mapped_column(ForeignKey("learning_paths.id"), index=True)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    module: Mapped[str] = mapped_column(String(200), nullable=False)
    task: Mapped[str] = mapped_column(String(500), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (UniqueConstraint("learning_path_id", "module", "task"),)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    college_id: Mapped[str | None] = mapped_column(ForeignKey("colleges.id"), index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
