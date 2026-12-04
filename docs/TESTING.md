# Testing

## Local checks

From `backend`:

```powershell
python -m pytest -q
python -m compileall -q app tests
```

From `frontend`:

```powershell
npm run build
```

Current automated backend coverage checks password hashing, CSRF, cookie consent, enrollment role restrictions, server-side session revocation, project/evidence review, tenant isolation, application matching and timed aptitude submissions.

These are focused application tests, not penetration testing or independent security validation. Browser end-to-end testing, PostgreSQL RLS testing, dependency scanning and sandbox escape tests remain outstanding.
