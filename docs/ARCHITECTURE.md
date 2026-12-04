# Architecture

EduBridge AI uses a React/TypeScript frontend and a FastAPI backend. PostgreSQL is the intended production database; SQLite remains available for local development.

## Trust boundaries

- Browser to reverse proxy/API.
- API to PostgreSQL.
- API to Redis and object storage.
- API to external identity and email providers.
- Agent workflows to allowlisted tools only.
- User-submitted code to a separate sandbox executor.

## Initial modules

The existing API domains cover authentication, students, skills/evidence, jobs, placement, aptitude assessment, consent, deterministic readiness guidance and administrative audit data. Additional module folders and external integrations are implemented incrementally.

## Current gaps

The current implementation is not production-ready. Uploads are disabled, the coding runner is not implemented, external OAuth/AI integrations are absent, refresh-token rotation and MFA are not implemented, and PostgreSQL RLS is not configured.
