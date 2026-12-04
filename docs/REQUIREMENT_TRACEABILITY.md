# Requirement traceability

| Requirement | Implementation | Verification |
|---|---|---|
| Role-based portals | React dashboards with role navigation, visible-record search, and role-checked FastAPI routes | Frontend build and API tests |
| Institution administration | Admin dashboard for tenant institutions, departments, paginated account directory, enrollment queue, audit activity, and audited T&P officer invitations | Institution, department, directory authorization/filtering, invitation, activation, and access-control tests |
| Student project portfolio | `student_projects` and student project APIs | Evidence workflow test |
| Student skill claims | Students can add deduplicated skill claims with levels; new claims stay unverified until evidence review | Skill claim persistence, duplicate, and validation tests |
| Skill evidence and review | `skill_evidence`, officer review API and audit records | Same-tenant and cross-tenant tests |
| Explainable skill gaps | `/api/ai/skill-gap` uses verified evidence | Endpoint test coverage pending |
| Learning-path progress | Students can complete/reopen roadmap tasks; progress is persisted per student and recalculated from saved tasks | Learning-path ownership, task validation, idempotency, and progress tests |
| Job matching | Verified skills and published CGPA criteria | Tenant-scoped application test |
| Placement applications | Open-job application with eligibility check and status view | API integration test |
| Placement drives and interviews | Persistent drive/interview records | Endpoint tests pending |
| Placement reports | Audited CSV export with tenant scoping, filters, and spreadsheet formula neutralization | Report tenant-isolation test |
| HttpOnly authentication | Short-lived HttpOnly access cookie | Live login smoke test |
| CSRF protection | Double-submit CSRF validation | Missing-token API test |
| Argon2id passwords | Argon2id hasher with legacy hash verification | Password tests |
| Server-side logout revocation | Stored auth session `jti` revocation | Revocation integration test |
| Tenant access | Server-derived institution filters and ownership checks | Cross-tenant API tests |
| Cookie preferences | Persistent essential/functional/analytics/marketing choices | Consent integration test |
| Aptitude test | 30 timed questions, private answer keys, one submission | Timed attempt tests |
| Student enrollment approval | Public student enrollment requests; T&P approval | Role-escalation test |
| Real-data startup | Demo seeding is opt-in and rejected in production; empty databases require a configured initial administrator | Real-mode configuration, bootstrap and production seed-marker tests |
| Resume storage | Disabled pending private storage and malware scanning | Explicit 503 response |
| Sandboxed coding | Not implemented; never execute submissions in API | Required before enabling coding |
| MFA and refresh-token rotation | Not implemented | Required follow-up |
| PostgreSQL RLS | Not implemented | Production blocker |
| External AI agents and fairness monitoring | Not implemented; current recommendations deterministic | Required follow-up |
| Quasar official PDF requirements | PDF not found in inspected workspace | Needs source PDF |
