from fastapi import FastAPI
from fastapi import Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from contextlib import asynccontextmanager
from sqlalchemy.orm import Session

from app.api.health import router as health_router
from app.api import auth, students, ai, jobs, placement, admin, consent, assessments, reports
from app.core.admin_setup import create_initial_admin
from app.core.config import settings
from app.core.database import Base, engine, SessionLocal, assert_schema_is_current
from app.core.security import hash_password
from app.models.entities import (
    AuditLog, College, Company, Department, Job, Role, Skill,
    StudentProfile, StudentSkill, VerificationStatus, User,
)


def seed_database(db: Session) -> None:
    if not settings.seed_demo_data:
        return
    if settings.environment.lower() == "production":
        raise RuntimeError("Demo data seeding is forbidden in production")
    if db.query(College).count() > 0:
        return

    colleges = [
        College(name="National Institute of Technology", code="NIT"),
        College(name="University Technology Campus", code="UTC"),
        College(name="Global Engineering College", code="GEC"),
    ]
    db.add_all(colleges)
    db.flush()

    departments = []
    for college in colleges:
        departments.extend([
            Department(college_id=college.id, name="Computer Science", code="CSE"),
            Department(college_id=college.id, name="Information Technology", code="IT"),
        ])
    db.add_all(departments)

    skill_names = [
        "Python", "SQL", "Excel", "Statistics", "Power BI", "Data Visualization",
        "JavaScript", "React", "Node.js", "Machine Learning", "Data Analysis",
        "Communication", "Git", "Cloud Computing", "TypeScript",
    ]
    skills = [Skill(name=name, category="Technical" if name != "Communication" else "Professional") for name in skill_names]
    db.add_all(skills)

    demo_users = [
        ("Aarav Student", "student@edubridge.demo", "Student@123", Role.STUDENT),
        ("Riya Recruiter", "recruiter@edubridge.demo", "Recruiter@123", Role.RECRUITER),
        ("Prof. Neha Officer", "tpo@edubridge.demo", "TPO@123", Role.TPO),
        ("Campus Administrator", "admin@edubridge.demo", "Admin@123", Role.ADMIN),
    ]
    created_users = {}
    for index, (name, email, password, role) in enumerate(demo_users):
        college_id = colleges[index % len(colleges)].id if role != Role.ADMIN else None
        user = User(
            name=name,
            email=email,
            password_hash=hash_password(password),
            role=role,
            college_id=college_id,
            is_active=True,
        )
        db.add(user)
        db.flush()
        created_users[role] = user
        if role == Role.STUDENT:
            profile = StudentProfile(
                user_id=user.id,
                college_id=colleges[0].id,
                department_id=departments[0].id,
                target_role="Data Analyst",
                cgpa=8.4,
                graduation_year=2027,
                readiness_score=68,
                bio="Synthetic demo student account.",
            )
            db.add(profile)

    for index in range(100):
        college = colleges[index % len(colleges)]
        department = next(dep for dep in departments if dep.college_id == college.id)
        user = User(
            name=f"Synthetic Student {index + 1}",
            email=f"student{index + 1}@edubridge.demo",
            password_hash=hash_password("Student@123"),
            role=Role.STUDENT,
            college_id=college.id,
        )
        db.add(user)
        db.flush()
        db.add(StudentProfile(
            user_id=user.id,
            college_id=college.id,
            department_id=department.id,
            target_role=["Data Analyst", "Full-Stack Developer", "AI/ML Engineer"][index % 3],
            cgpa=round(7.0 + (index % 20) * 0.08, 2),
            graduation_year=2027,
            readiness_score=45 + (index % 50),
        ))

    db.flush()
    student = created_users[Role.STUDENT]
    for index, skill in enumerate(skills[:10]):
        status = VerificationStatus.VERIFIED if index < 4 else (
            VerificationStatus.EVIDENCE_LINKED if index < 7 else VerificationStatus.CLAIMED
        )
        db.add(StudentSkill(
            student_id=student.id,
            college_id=colleges[0].id,
            skill_id=skill.id,
            level=min(5, 2 + index % 4),
            status=status,
            confidence=0.55 + index * 0.04,
            evidence_source="Synthetic demo evidence" if index < 7 else None,
        ))

    companies = [
        Company(name="Nimbus Technologies", sector="Software"),
        Company(name="DataCore Labs", sector="Analytics"),
        Company(name="BluePeak Systems", sector="FinTech"),
        Company(name="Orbit AI", sector="Artificial Intelligence"),
        Company(name="Apex Digital", sector="Consulting"),
    ]
    db.add_all(companies)
    db.flush()

    recruiter = created_users[Role.RECRUITER]
    titles = ["Data Analyst", "Full-Stack Developer", "Backend Developer", "Frontend Developer", "AI/ML Engineer"]
    skill_sets = {
        "Data Analyst": ["Python", "SQL", "Excel", "Statistics", "Power BI"],
        "Full-Stack Developer": ["JavaScript", "React", "Node.js", "SQL", "Git"],
        "Backend Developer": ["Python", "SQL", "Node.js", "Git", "Cloud Computing"],
        "Frontend Developer": ["JavaScript", "React", "TypeScript", "Git"],
        "AI/ML Engineer": ["Python", "Machine Learning", "Statistics", "SQL", "Data Analysis"],
    }
    for index in range(15):
        title = titles[index % len(titles)]
        db.add(Job(
            college_id=colleges[index % len(colleges)].id,
            company_id=companies[index % len(companies)].id,
            recruiter_id=recruiter.id,
            title=title,
            location=["Bengaluru", "Pune", "Hyderabad", "Remote"][index % 4],
            description=f"Build production-quality solutions as a {title}. Synthetic demo opportunity.",
            package_lpa=round(5.5 + (index % 7) * 1.2, 1),
            minimum_cgpa=7.0 if index % 2 == 0 else 7.5,
            required_skills=json.dumps(skill_sets[title]),
            status="Open",
        ))
    db.add(AuditLog(
        college_id=colleges[0].id,
        user_id=None,
        action="DEMO_DATA_SEEDED",
        details="Synthetic demo data initialization completed.",
    ))
    db.commit()


def bootstrap_initial_admin(db: Session) -> None:
    if db.query(User).filter(User.role == Role.ADMIN).first():
        return

    name = settings.initial_admin_name
    email = settings.initial_admin_email
    password = settings.initial_admin_password
    if not all(value and value.strip() for value in (name, email, password)):
        raise RuntimeError(
            "No administrator exists. Configure INITIAL_ADMIN_NAME, "
            "INITIAL_ADMIN_EMAIL, and INITIAL_ADMIN_PASSWORD for first startup."
        )

    create_initial_admin(db, name, email, password)


def refuse_seeded_production_database(db: Session) -> None:
    if settings.environment.lower() != "production":
        return
    demo_seed = db.query(AuditLog).filter(AuditLog.action == "DEMO_DATA_SEEDED").first()
    if demo_seed:
        raise RuntimeError(
            "Production startup refused: this database contains synthetic demo data. "
            "Use a clean database and load authorized institutional records."
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.environment.lower() == "production":
        assert_schema_is_current()
    else:
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        refuse_seeded_production_database(db)
        seed_database(db)
        bootstrap_initial_admin(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    description="Evidence-based campus placement intelligence platform",
    version="0.1.0",
    lifespan=lifespan,
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            public_auth = request.url.path in {
                "/api/auth/login",
                "/api/auth/register",
                "/api/auth/invitations/accept",
            }
            if not public_auth:
                csrf_cookie = request.cookies.get("edubridge_csrf")
                csrf_header = request.headers.get("X-CSRF-Token")
                if not csrf_cookie or not csrf_header or csrf_cookie != csrf_header:
                    return JSONResponse(
                        status_code=403,
                        content={"detail": "Valid CSRF token required"},
                    )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if settings.environment == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'self'"
        return response


app.add_middleware(SecurityHeadersMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api")
app.include_router(auth.router, prefix="/api/auth")
app.include_router(students.router, prefix="/api/students")
app.include_router(ai.router, prefix="/api/ai")
app.include_router(jobs.router, prefix="/api")
app.include_router(placement.router, prefix="/api/placement")
app.include_router(admin.router, prefix="/api/admin")
app.include_router(consent.router, prefix="/api/consent")
app.include_router(assessments.router, prefix="/api/assessments")
app.include_router(reports.router, prefix="/api/reports")


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "tagline": "From Verified Skills to Successful Placements",
        "docs": "/docs",
    }
