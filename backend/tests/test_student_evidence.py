from collections.abc import Generator
import csv
from datetime import datetime, timedelta, timezone
from io import StringIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.jobs import parse_required_skills
from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models.entities import (
    Application, College, Company, Job, Role, Skill, StudentProfile,
    StaffInvitation, StudentSkill, User, VerificationStatus,
)


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = test_sessions()
    password_hash = hash_password("Test-Password-123!")
    college_a = College(name="Test College A", code="TCA")
    college_b = College(name="Test College B", code="TCB")
    db.add_all([college_a, college_b])
    db.flush()
    db.add_all([
        User(name="Test Student", email="student@example.com", password_hash=password_hash, role=Role.STUDENT, college_id=college_a.id),
        User(name="Other Test Student", email="student-b@example.com", password_hash=password_hash, role=Role.STUDENT, college_id=college_a.id),
        User(name="College A Officer", email="officer-a@example.com", password_hash=password_hash, role=Role.TPO, college_id=college_a.id),
        User(name="College B Officer", email="officer-b@example.com", password_hash=password_hash, role=Role.TPO, college_id=college_b.id),
        User(name="Test Recruiter", email="recruiter@example.com", password_hash=password_hash, role=Role.RECRUITER, college_id=college_a.id),
        User(name="Test Admin", email="admin@example.com", password_hash=password_hash, role=Role.ADMIN),
    ])
    db.flush()
    student = db.query(User).filter(User.email == "student@example.com").one()
    recruiter = db.query(User).filter(User.email == "recruiter@example.com").one()
    skill = Skill(name="Python", category="Technical")
    company = Company(name="Test Company", sector="Software")
    db.add_all([skill, company])
    db.flush()
    db.add(StudentProfile(user_id=student.id, college_id=college_a.id, cgpa=8.5, graduation_year=2027))
    db.add(StudentSkill(
        student_id=student.id,
        college_id=college_a.id,
        skill_id=skill.id,
        level=4,
        status=VerificationStatus.VERIFIED,
        confidence=0.95,
    ))
    db.add(Job(
        college_id=college_a.id,
        company_id=company.id,
        recruiter_id=recruiter.id,
        title="Python Engineer",
        location="Remote",
        description="A test role",
        package_lpa=10,
        minimum_cgpa=7.5,
        required_skills='["Python"]',
        status="Open",
    ))
    db.commit()
    db.close()

    def override_get_db():
        session = test_sessions()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    yield test_client
    test_client.close()
    app.dependency_overrides.clear()
    engine.dispose()


def sign_in(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "Test-Password-123!"},
    )
    assert response.status_code == 200
    return client.cookies["edubridge_csrf"]


def test_authenticated_csrf_token_is_available_to_the_trusted_frontend(client: TestClient) -> None:
    login_response = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "Test-Password-123!"},
    )
    assert login_response.status_code == 200
    assert login_response.json()["csrf_token"] == client.cookies["edubridge_csrf"]

    current_user = client.get("/api/auth/me")
    assert current_user.status_code == 200
    assert current_user.json()["csrf_token"] == client.cookies["edubridge_csrf"]


def test_admin_account_directory_filters_paginates_and_requires_admin(client: TestClient) -> None:
    sign_in(client, "admin@example.com")

    page = client.get("/api/admin/users?offset=1&limit=2")
    assert page.status_code == 200
    assert page.json()["total"] == 6
    assert page.json()["offset"] == 1
    assert len(page.json()["items"]) == 2

    matching = client.get("/api/admin/users?role=student&search=Other")
    assert matching.status_code == 200
    assert matching.json()["total"] == 1
    account = matching.json()["items"][0]
    assert account["email"] == "student-b@example.com"
    assert account["college_name"] == "Test College A"
    assert account["status"] == "active"

    sign_in(client, "officer-a@example.com")
    forbidden = client.get("/api/admin/users")
    assert forbidden.status_code == 403


def test_admin_can_create_college_and_duplicate_code_is_rejected(client: TestClient) -> None:
    csrf_token = sign_in(client, "admin@example.com")
    response = client.post(
        "/api/admin/colleges",
        headers={"X-CSRF-Token": csrf_token},
        json={"name": "  New Institution  ", "code": "new-01"},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "New Institution"
    assert response.json()["code"] == "NEW-01"

    duplicate = client.post(
        "/api/admin/colleges",
        headers={"X-CSRF-Token": csrf_token},
        json={"name": "Duplicate Institution", "code": "NEW-01"},
    )
    assert duplicate.status_code == 409


def test_admin_cannot_create_college_with_blank_name(client: TestClient) -> None:
    csrf_token = sign_in(client, "admin@example.com")
    response = client.post(
        "/api/admin/colleges",
        headers={"X-CSRF-Token": csrf_token},
        json={"name": "  ", "code": "BLANK"},
    )
    assert response.status_code == 422


def test_admin_can_create_departments_and_department_codes_are_institution_scoped(client: TestClient) -> None:
    admin_csrf = sign_in(client, "admin@example.com")
    colleges = client.get("/api/admin/colleges").json()
    college_a = next(college for college in colleges if college["name"] == "Test College A")
    college_b = next(college for college in colleges if college["name"] == "Test College B")

    created = client.post(
        f"/api/admin/colleges/{college_a['id']}/departments",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "  Computer Science  ", "code": "cse"},
    )
    assert created.status_code == 201
    assert created.json()["name"] == "Computer Science"
    assert created.json()["code"] == "CSE"

    duplicate = client.post(
        f"/api/admin/colleges/{college_a['id']}/departments",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Duplicate Department", "code": "CSE"},
    )
    assert duplicate.status_code == 409

    same_code_other_college = client.post(
        f"/api/admin/colleges/{college_b['id']}/departments",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Computer Systems Engineering", "code": "CSE"},
    )
    assert same_code_other_college.status_code == 201

    updated_college_a = next(
        college for college in client.get("/api/admin/colleges").json()
        if college["id"] == college_a["id"]
    )
    assert updated_college_a["departments"] == 1
    assert updated_college_a["department_list"][0]["code"] == "CSE"

    tpo_csrf = sign_in(client, "officer-a@example.com")
    forbidden = client.post(
        f"/api/admin/colleges/{college_a['id']}/departments",
        headers={"X-CSRF-Token": tpo_csrf},
        json={"name": "Unauthorized Department", "code": "UNAUTH"},
    )
    assert forbidden.status_code == 403


def test_admin_staff_invitation_is_hashed_single_use_and_creates_scoped_tpo(client: TestClient) -> None:
    admin_csrf = sign_in(client, "admin@example.com")
    college = next(
        row for row in client.get("/api/admin/colleges").json()
        if row["name"] == "Test College A"
    )
    invite = client.post(
        "/api/admin/invitations",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "name": "New T&P Officer",
            "email": "new-officer@example.com",
            "college_id": college["id"],
        },
    )
    assert invite.status_code == 201
    invitation_data = invite.json()
    token = invitation_data["acceptance_path"].split("invite=", 1)[1]
    assert invitation_data["status"] == "pending"

    invitation_list = client.get("/api/admin/invitations")
    assert invitation_list.status_code == 200
    listed_invitation = next(row for row in invitation_list.json() if row["id"] == invitation_data["id"])
    assert "acceptance_path" not in listed_invitation
    assert "token_hash" not in listed_invitation

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        stored_invitation = db.query(StaffInvitation).filter(StaffInvitation.id == invitation_data["id"]).one()
        assert stored_invitation.token_hash != token
        assert len(stored_invitation.token_hash) == 64
    finally:
        db.close()
        db_generator.close()

    duplicate = client.post(
        "/api/admin/invitations",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "name": "New T&P Officer",
            "email": "new-officer@example.com",
            "college_id": college["id"],
        },
    )
    assert duplicate.status_code == 409

    accepted = client.post(
        "/api/auth/invitations/accept",
        json={"token": token, "password": "New-Staff-Password-12345!"},
    )
    assert accepted.status_code == 201
    assert accepted.json()["role"] == "tpo"
    assert accepted.json()["college_name"] == "Test College A"

    created_account = client.post(
        "/api/auth/login",
        json={"email": "new-officer@example.com", "password": "New-Staff-Password-12345!"},
    )
    assert created_account.status_code == 200
    assert created_account.json()["user"]["college_id"] == college["id"]

    reused = client.post(
        "/api/auth/invitations/accept",
        json={"token": token, "password": "Another-Staff-Password-12345!"},
    )
    assert reused.status_code == 409


def test_admin_can_revoke_staff_invitation_and_tpo_cannot_create_one(client: TestClient) -> None:
    admin_csrf = sign_in(client, "admin@example.com")
    college = next(
        row for row in client.get("/api/admin/colleges").json()
        if row["name"] == "Test College A"
    )
    invitation = client.post(
        "/api/admin/invitations",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "name": "Invite to Revoke",
            "email": "revoke@example.com",
            "college_id": college["id"],
        },
    ).json()
    token = invitation["acceptance_path"].split("invite=", 1)[1]

    tpo_csrf = sign_in(client, "officer-a@example.com")
    forbidden = client.post(
        "/api/admin/invitations",
        headers={"X-CSRF-Token": tpo_csrf},
        json={
            "name": "Unauthorized Invite",
            "email": "unauthorized@example.com",
            "college_id": college["id"],
        },
    )
    assert forbidden.status_code == 403

    admin_csrf = sign_in(client, "admin@example.com")
    revoked = client.post(
        f"/api/admin/invitations/{invitation['id']}/revoke",
        headers={"X-CSRF-Token": admin_csrf},
    )
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"

    accepted = client.post(
        "/api/auth/invitations/accept",
        json={"token": token, "password": "New-Staff-Password-12345!"},
    )
    assert accepted.status_code == 409


def test_expired_staff_invitation_cannot_activate_an_account(client: TestClient) -> None:
    admin_csrf = sign_in(client, "admin@example.com")
    college = next(
        row for row in client.get("/api/admin/colleges").json()
        if row["name"] == "Test College A"
    )
    invitation = client.post(
        "/api/admin/invitations",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "name": "Expired Invite",
            "email": "expired-officer@example.com",
            "college_id": college["id"],
        },
    ).json()
    token = invitation["acceptance_path"].split("invite=", 1)[1]

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        stored_invitation = db.query(StaffInvitation).filter(
            StaffInvitation.id == invitation["id"]
        ).one()
        stored_invitation.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()
        db_generator.close()

    accepted = client.post(
        "/api/auth/invitations/accept",
        json={"token": token, "password": "New-Staff-Password-12345!"},
    )
    assert accepted.status_code == 410


def test_placement_report_is_tenant_scoped_and_safe_for_spreadsheets(client: TestClient) -> None:
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        college_a = db.query(College).filter(College.code == "TCA").one()
        college_b = db.query(College).filter(College.code == "TCB").one()
        student_a = db.query(User).filter(User.email == "student@example.com").one()
        job_a = db.query(Job).filter(Job.title == "Python Engineer").one()
        company_b = Company(name="Other Test Company", sector="Software")
        db.add(company_b)
        db.flush()
        student_b = User(
            name="Other College Candidate",
            email="other-student@example.com",
            password_hash=hash_password("Test-Password-123!"),
            role=Role.STUDENT,
            college_id=college_b.id,
        )
        db.add(student_b)
        db.flush()
        job_b = Job(
            college_id=college_b.id,
            company_id=company_b.id,
            recruiter_id=db.query(User).filter(User.email == "officer-b@example.com").one().id,
            title="Other College Role",
            location="Remote",
            description="Tenant isolation test",
            status="Open",
        )
        db.add(job_b)
        student_a.name = "=1+1"
        db.flush()
        db.add_all([
            Application(
                college_id=college_a.id,
                job_id=job_a.id,
                student_id=student_a.id,
                match_percentage=91,
                status="Applied",
            ),
            Application(
                college_id=college_b.id,
                job_id=job_b.id,
                student_id=student_b.id,
                match_percentage=87,
                status="Applied",
            ),
        ])
        db.commit()
    finally:
        db.close()
        db_generator.close()

    sign_in(client, "officer-a@example.com")
    response = client.get("/api/reports/placements?status=Applied")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == 'attachment; filename="placement-report.csv"'
    assert "text/csv" in response.headers["content-type"]
    tpo_rows = list(csv.DictReader(StringIO(response.text.lstrip("\ufeff"))))
    assert len(tpo_rows) == 1
    assert tpo_rows[0]["Student"] == "'=1+1"
    assert tpo_rows[0]["Job title"] == "Python Engineer"

    sign_in(client, "admin@example.com")
    admin_report = client.get("/api/reports/placements?status=Applied")
    assert admin_report.status_code == 200
    admin_rows = list(csv.DictReader(StringIO(admin_report.text.lstrip("\ufeff"))))
    assert len(admin_rows) == 2

    sign_in(client, "recruiter@example.com")
    forbidden = client.get("/api/reports/placements")
    assert forbidden.status_code == 403


def test_project_evidence_requires_authorised_tenant_officer(client: TestClient) -> None:
    student_csrf = sign_in(client, "student@example.com")
    project = client.post(
        "/api/students/projects",
        headers={"X-CSRF-Token": student_csrf},
        json={
            "title": "Portfolio API",
            "description": "A test project",
            "repository_url": "https://example.invalid/repository",
        },
    )
    assert project.status_code == 201

    evidence = client.post(
        "/api/students/evidence",
        headers={"X-CSRF-Token": student_csrf},
        json={
            "skill_name": "Python",
            "evidence_type": "project",
            "title": "Portfolio API implementation",
            "project_id": project.json()["id"],
        },
    )
    assert evidence.status_code == 201
    evidence_id = evidence.json()["id"]
    assert evidence.json()["status"] == "Evidence-linked"

    other_officer_csrf = sign_in(client, "officer-b@example.com")
    other_tenant_response = client.post(
        f"/api/students/evidence/{evidence_id}/verification",
        headers={"X-CSRF-Token": other_officer_csrf},
        json={"decision": "Verified", "reason": "Reviewed evidence"},
    )
    assert other_tenant_response.status_code == 404

    officer_csrf = sign_in(client, "officer-a@example.com")
    verification = client.post(
        f"/api/students/evidence/{evidence_id}/verification",
        headers={"X-CSRF-Token": officer_csrf},
        json={"decision": "Verified", "reason": "Project reviewed"},
    )
    assert verification.status_code == 200
    assert verification.json()["status"] == "Verified"


def test_student_skill_claims_are_persistent_unverified_and_duplicate_safe(client: TestClient) -> None:
    csrf = sign_in(client, "student@example.com")
    add_headers = {"X-CSRF-Token": csrf}
    payload = {"name": "  TypeScript  ", "level": 3}

    created = client.post("/api/students/skills", headers=add_headers, json=payload)
    assert created.status_code == 200
    assert created.json() == {"name": "TypeScript", "status": "Claimed", "created": True}

    skills = client.get("/api/students/skills")
    assert any(skill["name"] == "TypeScript" and skill["status"] == "Claimed" for skill in skills.json())

    duplicate = client.post("/api/students/skills", headers=add_headers, json=payload)
    assert duplicate.status_code == 200
    assert duplicate.json()["created"] is False
    assert sum(skill["name"] == "TypeScript" for skill in client.get("/api/students/skills").json()) == 1

    invalid_level = client.post(
        "/api/students/skills",
        headers=add_headers,
        json={"name": "Go", "level": 6},
    )
    assert invalid_level.status_code == 422


def test_state_changes_require_csrf(client: TestClient) -> None:
    sign_in(client, "student@example.com")
    response = client.post(
        "/api/students/projects",
        json={"title": "Should not be created"},
    )
    assert response.status_code == 403


def test_job_skill_parser_accepts_existing_seed_format() -> None:
    assert parse_required_skills("['Python', 'SQL']") == ["Python", "SQL"]


def test_cookie_preferences_default_to_essential_only(client: TestClient) -> None:
    csrf = sign_in(client, "student@example.com")
    default_preferences = client.get("/api/consent/preferences")
    assert default_preferences.status_code == 200
    assert default_preferences.json()["essential"] is True
    assert default_preferences.json()["analytics"] is False
    assert default_preferences.json()["marketing"] is False

    updated = client.put(
        "/api/consent/preferences",
        headers={"X-CSRF-Token": csrf},
        json={"functional": True, "analytics": True, "marketing": False},
    )
    assert updated.status_code == 200
    assert updated.json()["functional"] is True
    assert updated.json()["analytics"] is True
    assert updated.json()["marketing"] is False


def test_public_enrollment_cannot_assign_privileged_role(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "name": "New Student",
            "email": "new-student@example.com",
            "password": "Long-Test-Password-123!",
            "college_code": "TCA",
            "role": "admin",
            "college_id": "attacker-controlled",
        },
    )
    assert response.status_code == 201
    assert response.json()["status"] == "pending_institution_approval"

    login = client.post(
        "/api/auth/login",
        json={"email": "new-student@example.com", "password": "Long-Test-Password-123!"},
    )
    assert login.status_code == 401

    tpo_csrf = sign_in(client, "officer-a@example.com")
    enrollment = client.get("/api/admin/enrollments")
    assert enrollment.status_code == 200
    pending = next(item for item in enrollment.json() if item["email"] == "new-student@example.com")
    approved = client.post(
        f"/api/admin/enrollments/{pending['id']}/approve",
        headers={"X-CSRF-Token": tpo_csrf},
    )
    assert approved.status_code == 200


def test_logout_revokes_the_server_side_session(client: TestClient) -> None:
    csrf = sign_in(client, "student@example.com")
    access_cookie = client.cookies["edubridge_access"]
    response = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 200
    client.cookies.set("edubridge_access", access_cookie)
    revoked = client.get("/api/auth/me")
    assert revoked.status_code == 401


def test_job_applications_and_candidate_search_are_tenant_scoped(client: TestClient) -> None:
    student_csrf = sign_in(client, "student@example.com")
    jobs = client.get("/api/jobs")
    assert jobs.status_code == 200
    job = jobs.json()[0]
    application = client.post(
        f"/api/jobs/{job['id']}/apply",
        headers={"X-CSRF-Token": student_csrf},
    )
    assert application.status_code == 200
    assert application.json()["status"] == "Applied"

    sign_in(client, "officer-a@example.com")
    candidates = client.get(f"/api/jobs/{job['id']}/candidates")
    assert candidates.status_code == 200
    assert candidates.json()[0]["application_id"] == application.json()["id"]
    assert candidates.json()[0]["matched_skills"] == ["Python"]

    sign_in(client, "officer-b@example.com")
    cross_tenant = client.get(f"/api/jobs/{job['id']}/candidates")
    assert cross_tenant.status_code == 404


def test_aptitude_attempt_is_timed_private_and_single_submit(client: TestClient) -> None:
    csrf = sign_in(client, "student@example.com")
    started = client.post(
        "/api/assessments/aptitude/start",
        headers={"X-CSRF-Token": csrf},
    )
    assert started.status_code == 201
    attempt = started.json()
    assert len(attempt["questions"]) == 30
    assert all("answer_index" not in question for question in attempt["questions"])

    second_attempt = client.post(
        "/api/assessments/aptitude/start",
        headers={"X-CSRF-Token": csrf},
    )
    assert second_attempt.status_code == 409

    submitted = client.post(
        f"/api/assessments/attempts/{attempt['attempt_id']}/submit",
        headers={"X-CSRF-Token": csrf},
        json={"answers": {}},
    )
    assert submitted.status_code == 200
    assert submitted.json()["score"] == 0
    assert submitted.json()["total_questions"] == 30

    duplicate = client.post(
        f"/api/assessments/attempts/{attempt['attempt_id']}/submit",
        headers={"X-CSRF-Token": csrf},
        json={"answers": {}},
    )
    assert duplicate.status_code == 409


def test_learning_path_task_completion_is_persistent_and_student_scoped(client: TestClient) -> None:
    csrf = sign_in(client, "student@example.com")
    generated = client.post(
        "/api/ai/learning-path",
        headers={"X-CSRF-Token": csrf},
        json={"target_role": "Data Analyst"},
    )
    assert generated.status_code == 200

    learning_path = client.get("/api/students/learning-path").json()
    assert learning_path["id"]
    assert learning_path["progress"] == 0
    mission = learning_path["roadmap"][0]
    task = mission["tasks"][0]
    update_url = "/api/students/learning-path/tasks"

    invalid_task = client.put(
        update_url,
        headers={"X-CSRF-Token": csrf},
        json={
            "path_id": learning_path["id"],
            "module": mission["module"],
            "task": "A task not on this roadmap",
            "completed": True,
        },
    )
    assert invalid_task.status_code == 422

    completed = client.put(
        update_url,
        headers={"X-CSRF-Token": csrf},
        json={
            "path_id": learning_path["id"],
            "module": mission["module"],
            "task": task,
            "completed": True,
        },
    )
    assert completed.status_code == 200
    expected_progress = round(100 / sum(len(item["tasks"]) for item in learning_path["roadmap"]))
    assert completed.json()["progress"] == expected_progress
    assert completed.json()["completed_tasks"] == [{"module": mission["module"], "task": task}]
    persisted = client.get("/api/students/learning-path")
    assert persisted.json()["progress"] == expected_progress
    assert persisted.json()["completed_tasks"] == [{"module": mission["module"], "task": task}]

    duplicate = client.put(
        update_url,
        headers={"X-CSRF-Token": csrf},
        json={
            "path_id": learning_path["id"],
            "module": mission["module"],
            "task": task,
            "completed": True,
        },
    )
    assert duplicate.json()["progress"] == expected_progress

    sign_in(client, "student-b@example.com")
    forbidden = client.put(
        update_url,
        headers={"X-CSRF-Token": client.cookies["edubridge_csrf"]},
        json={
            "path_id": learning_path["id"],
            "module": mission["module"],
            "task": task,
            "completed": True,
        },
    )
    assert forbidden.status_code == 404

    csrf = sign_in(client, "student@example.com")
    reopened = client.put(
        update_url,
        headers={"X-CSRF-Token": csrf},
        json={
            "path_id": learning_path["id"],
            "module": mission["module"],
            "task": task,
            "completed": False,
        },
    )
    assert reopened.status_code == 200
    assert reopened.json()["progress"] == 0
    assert reopened.json()["completed_tasks"] == []


def test_shortlisting_requires_reason_and_interview_uses_approved_application(client: TestClient) -> None:
    student_csrf = sign_in(client, "student@example.com")
    job = client.get("/api/jobs").json()[0]
    application = client.post(
        f"/api/jobs/{job['id']}/apply",
        headers={"X-CSRF-Token": student_csrf},
    ).json()

    tpo_csrf = sign_in(client, "officer-a@example.com")
    created = client.post(
        "/api/placement/shortlists",
        headers={"X-CSRF-Token": tpo_csrf},
        json={"job_id": job["id"]},
    )
    assert created.status_code == 200
    shortlist = client.get("/api/placement/shortlists").json()[0]
    assert shortlist["application_id"] == application["id"]

    rejected_missing_reason = client.post(
        "/api/placement/approvals",
        headers={"X-CSRF-Token": tpo_csrf},
        json={"shortlist_id": shortlist["id"], "decision": "Approved"},
    )
    assert rejected_missing_reason.status_code == 422
    approved = client.post(
        "/api/placement/approvals",
        headers={"X-CSRF-Token": tpo_csrf},
        json={"shortlist_id": shortlist["id"], "decision": "Approved", "reason": "Officer reviewed the candidate evidence"},
    )
    assert approved.status_code == 200

    recruiter_csrf = sign_in(client, "recruiter@example.com")
    interview = client.post(
        "/api/placement/interviews",
        headers={"X-CSRF-Token": recruiter_csrf},
        json={
            "application_id": application["id"],
            "scheduled_at": "2027-01-15T10:00:00+05:30",
            "mode": "Online",
            "meeting_link": "https://meet.example.com/interview",
        },
    )
    assert interview.status_code == 200
    assert len(client.get("/api/placement/interviews").json()) == 1
