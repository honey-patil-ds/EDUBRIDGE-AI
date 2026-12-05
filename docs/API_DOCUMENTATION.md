# API documentation

The running API exposes generated OpenAPI documentation at `/docs` and `/openapi.json`.

## Implemented route groups

- `/api/auth`: login, logout, current user, institution-approved student enrollment, invited staff account activation.
- `/api/students`: profile, skills, projects, evidence, officer evidence review, learning path.
- `/api/jobs` and `/api/companies`: jobs, applications, recruiter candidate views.
- `/api/ai`: deterministic skill gap, learning path and job match guidance.
- `/api/placement`: drives, shortlists, approvals, interviews and measured analytics.
- `/api/assessments`: timed aptitude assessment attempts and results.
- `/api/consent`: cookie preference read/write.
- `/api/admin`: institutions and departments, staff invitations, pending enrollment review and audit logs.
- `/api/reports`: tenant-scoped placement CSV exports for T&P officers and administrators.

Authenticated write requests require the CSRF cookie value in `X-CSRF-Token`. The login response and authenticated `GET /api/auth/me` response expose that CSRF token to the configured frontend, allowing a cross-origin frontend/API deployment to send the double-submit header without weakening the HttpOnly access-token cookie. Access tokens are not returned in JSON.

Students can add claimed skills with `POST /api/students/skills`; claims remain unverified until supported by reviewed evidence. Students can read their latest learning path with `GET /api/students/learning-path` and update a task with `PUT /api/students/learning-path/tasks`. The update body contains `path_id`, `module`, `task`, and `completed`; the server verifies ownership and membership in the saved roadmap, then returns recalculated progress and completed tasks.

Administrators can create an institution with `POST /api/admin/colleges` using `{ "name": "...", "code": "..." }`. Names are trimmed and validated; institution codes are normalized to uppercase and must be unique.

Administrators can create institution-scoped departments with `POST /api/admin/colleges/{college_id}/departments`. They can invite T&P officers with `POST /api/admin/invitations`; the returned acceptance path contains a single-use token that expires after 72 hours. Only the token hash is stored. The administrator must share the link through an approved channel because outbound email is not configured. Invitees activate with `POST /api/auth/invitations/accept` and a password of at least 14 characters. Pending invitations can be revoked with `POST /api/admin/invitations/{invitation_id}/revoke`.

Administrators can review the platform account directory with `GET /api/admin/users`. It supports `role`, `college_id`, and `search` filters, plus bounded `offset`/`limit` pagination (maximum 100 records per page). Each row includes role, institution, active/pending status, and creation time; only administrators can access the directory.

`GET /api/reports/placements` exports placement applications as CSV. T&P officers are limited to their institution; administrators are scoped to their institution when assigned, otherwise they can export across institutions. Optional `status` and `job_id` filters are supported; exports above 10,000 rows must be narrowed. Each export is audited, and spreadsheet formula prefixes in text fields are neutralized.

Unimplemented business domains are not represented as working APIs. See `REQUIREMENT_TRACEABILITY.md`.
