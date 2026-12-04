# Database schema

PostgreSQL is the target transactional database. Local development may use SQLite. SQLAlchemy metadata currently creates tables at application startup; production migrations must replace this startup behavior before deployment.

## Current entities

- `users`, `auth_sessions`: identity, role, institution membership and revocable access sessions.
- `staff_invitations`: institution-scoped T&P officer invitations; only the one-time token hash is stored, with expiry, acceptance and revocation timestamps.
- `colleges`, `departments`: institution tenancy.
- `student_profiles`: academic and career profile fields.
- `skills`, `student_skills`, `skill_evidence`, `student_projects`: claims, evidence and project metadata.
- `cookie_preferences`: optional-cookie consent state and policy version.
- `companies`, `jobs`, `job_applications`: opportunities and student applications.
- `shortlists`, `placement_drives`, `interviews`: human-reviewed placement workflow.
- `assessment_attempts`: private question snapshot, answers and score.
- `learning_paths`, `learning_path_tasks`: roadmap snapshots and student-owned task completion records.
- `audit_logs`: application audit events. Records are not yet stored in a separately protected append-only system.

## Tenant boundary

Student, job, evidence, application and placement records carry a college ID. API access derives the college from the authenticated database user, not request payloads. PostgreSQL Row-Level Security is not yet configured; database-level tenant isolation is a production blocker.
