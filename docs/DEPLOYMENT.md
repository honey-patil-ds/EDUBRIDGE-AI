# Deployment

Local development may use `docker compose up --build` after copying `.env.example` to `.env`. The current runtime environment does not have Docker installed; running servers directly is possible with Uvicorn and Vite.

## Render preview (not for real institutional data)

The root `render.yaml` defines a static frontend, a Docker-based API, and a private-network PostgreSQL database in Singapore. All three use Render's free preview plans; the API and database can sleep or expire, and the free database is temporary. Do not use this configuration for production or store real student/employer records in it.

To create the preview, push this repository to GitHub, sign in to Render, choose **New → Blueprint**, select this repository and branch, and review the resources before applying. Render will prompt for `INITIAL_ADMIN_NAME`, `INITIAL_ADMIN_EMAIL`, and `INITIAL_ADMIN_PASSWORD`; enter those values in Render's secret form, never in source control or chat. Use a unique password of at least 14 characters. The API applies Alembic migrations before starting and seeds no demo data.

After deployment, use the generated static-site URL to sign in and the API's `/api/health` endpoint to confirm service health. This preview is for functional testing only. PostgreSQL row-level tenant isolation and independent production verification remain required before production deployment.

For a real-data deployment, leave `SEED_DEMO_DATA=false` and use a clean database. The application refuses production startup if the database contains the demo-seed audit marker. In production, schema creation is no longer performed by application startup: run `python -m alembic upgrade head` as a deployment migration step. Startup checks that the database is at the current migration head and refuses to serve an unmigrated schema.

On first startup, provide `INITIAL_ADMIN_NAME`, `INITIAL_ADMIN_EMAIL`, and a unique password of at least 14 characters through the deployment secret store. After the initial administrator is created, remove the password from the environment. Never reuse the repository's synthetic SQLite database for institutional records.

The initial Alembic revision is a baseline for new databases. Existing databases created with `Base.metadata.create_all` are not automatically stamped as migrated: back them up, compare their schema with the baseline, and only then use Alembic's reviewed `stamp` procedure. Do not run the baseline upgrade against an existing populated database without a migration plan.

Before any production deployment:

1. Use managed PostgreSQL, Redis and private S3-compatible storage.
2. Configure and exercise reviewed Alembic migrations for every supported database engine, including upgrade and rollback procedures.
3. Configure HTTPS, `COOKIE_SECURE=true`, a strong unique JWT secret and exact CORS origins.
4. Configure backups, alerting, centralized secret management and restricted network policies.
5. Add PostgreSQL RLS and test cross-tenant access.
6. Configure malware scanning before enabling file uploads.
7. Configure approved student/employer data imports and identity/email verification before onboarding real accounts.

Production release is not currently supported or validated. PostgreSQL row-level tenant isolation, independent production security testing, backups/restore drills, and deployment-provider configuration still need completion before real institutional data is hosted.
