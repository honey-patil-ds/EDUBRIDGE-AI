# Deployment

Local development may use `docker compose up --build` after copying `.env.example` to `.env`. The current runtime environment does not have Docker installed; running servers directly is possible with Uvicorn and Vite.

For a real-data deployment, leave `SEED_DEMO_DATA=false` and use a clean database. The application refuses production startup if the database contains the demo-seed audit marker. On first startup, provide `INITIAL_ADMIN_NAME`, `INITIAL_ADMIN_EMAIL`, and a unique password of at least 14 characters through the deployment secret store. After the initial administrator is created, remove the password from the environment. Never reuse the repository's synthetic SQLite database for institutional records.

Before any production deployment:

1. Use managed PostgreSQL, Redis and private S3-compatible storage.
2. Replace `Base.metadata.create_all` startup behavior with reviewed Alembic migrations.
3. Configure HTTPS, `COOKIE_SECURE=true`, a strong unique JWT secret and exact CORS origins.
4. Configure backups, alerting, centralized secret management and restricted network policies.
5. Add PostgreSQL RLS and test cross-tenant access.
6. Configure malware scanning before enabling file uploads.
7. Configure approved student/employer data imports and identity/email verification before onboarding real accounts.

Production release is not currently supported or validated.
