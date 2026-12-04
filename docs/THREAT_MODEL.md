# Threat model

## Assets

- Student identity and academic data.
- Recruiter and company information.
- Evidence, certificates and resumes.
- Eligibility and placement decisions.
- Authentication and session secrets.
- Audit and consent records.
- AI prompts, tool calls and recommendations.

## Primary threats

- Broken object-level authorization and cross-tenant access.
- Session theft or CSRF.
- Credential attacks and account enumeration.
- Malicious uploads and unsafe code execution.
- Prompt injection and overprivileged AI tools.
- Protected-trait or unfair candidate ranking.
- Audit log tampering.
- Secrets in source control or browser storage.

## Mitigations

Tenant ownership is derived from the authenticated user, not frontend input. Mutating requests require a matching CSRF cookie/header pair. Student evidence remains subject to explicit verification. AI outputs are advisory and include human-review disclaimers. Production deployments must isolate code execution and enforce PostgreSQL RLS.
