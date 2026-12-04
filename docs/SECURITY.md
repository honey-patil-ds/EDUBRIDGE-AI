# Security

## Implemented controls

- Argon2id password hashing for newly created passwords.
- Short-lived JWT sessions in HttpOnly cookies.
- CSRF checks for state-changing requests.
- CORS restricted to configured origins.
- X-Content-Type-Options, Referrer-Policy, frame denial and permission policy headers.
- HSTS and CSP in production mode.
- Server-side role and tenant checks.
- Server-side session records with logout revocation.
- New student accounts default to pending institution approval; public registration cannot assign privileged roles.
- User-scoped evidence/project records and officer review reasons.
- File upload is disabled until private storage and malware scanning are configured.
- Audit event records with role-restricted access.

## Explicit limitations

This repository does not claim penetration testing, regulatory compliance or certification. Refresh-token rotation, MFA, email verification, rate limiting, malware scanning, WAF controls, PostgreSQL RLS, sandboxed code execution, tamper-evident audit storage and independent penetration tests remain required before production release.
