from collections.abc import Generator

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.admin_setup import create_initial_admin
from app.core.config import Settings, settings
from app.core.database import Base, assert_schema_is_current, normalize_database_url
from app.core.security import verify_password
from app.main import bootstrap_initial_admin, refuse_seeded_production_database, seed_database
from app.models.entities import AuditLog, College, Role, User


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    yield session
    session.close()
    engine.dispose()


def test_demo_data_is_not_seeded_by_default(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "seed_demo_data", False)

    seed_database(db_session)

    assert db_session.query(College).count() == 0
    assert db_session.query(User).count() == 0


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("postgres://user:pass@db.example/app", "postgresql+psycopg://user:pass@db.example/app"),
        ("postgresql://user:pass@db.example/app", "postgresql+psycopg://user:pass@db.example/app"),
        ("postgresql+psycopg://user:pass@db.example/app", "postgresql+psycopg://user:pass@db.example/app"),
        ("sqlite:///./app.db", "sqlite:///./app.db"),
    ],
)
def test_database_url_uses_installed_postgres_driver(url: str, expected: str) -> None:
    assert normalize_database_url(url) == expected


def test_production_schema_check_rejects_an_unmigrated_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = create_engine("sqlite://", poolclass=StaticPool)
    monkeypatch.setattr("app.core.database.engine", engine)

    with pytest.raises(RuntimeError, match="migrations are missing"):
        assert_schema_is_current()

    engine.dispose()


def test_production_cors_accepts_render_service_hosts() -> None:
    config = Settings(
        environment="production",
        jwt_secret_key="a-unique-production-secret-with-at-least-32-characters",
        cookie_secure=True,
        allowed_origins="edubridge-ui.onrender.com",
    )

    assert config.cors_origins == ["https://edubridge-ui.onrender.com"]


@pytest.mark.parametrize(
    "origins",
    [
        "http://localhost:5173",
        "*",
        "https://edubridge.example/path",
        "",
    ],
)
def test_production_rejects_unsafe_cors_origins(origins: str) -> None:
    with pytest.raises(ValidationError, match="HTTPS CORS origin allowlist"):
        Settings(
            environment="production",
            jwt_secret_key="a-unique-production-secret-with-at-least-32-characters",
            cookie_secure=True,
            allowed_origins=origins,
        )


def test_production_configuration_rejects_demo_data() -> None:
    with pytest.raises(ValidationError, match="SEED_DEMO_DATA must be disabled"):
        Settings(
            environment="production",
            jwt_secret_key="a-unique-production-secret-with-at-least-32-characters",
            cookie_secure=True,
            allowed_origins="https://edubridge.example",
            seed_demo_data=True,
        )


def test_demo_seeding_is_blocked_in_production(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "seed_demo_data", True)

    with pytest.raises(RuntimeError, match="forbidden in production"):
        seed_database(db_session)


def test_production_refuses_a_database_marked_with_demo_seed_data(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(AuditLog(action="DEMO_DATA_SEEDED", details="Synthetic test marker"))
    db_session.commit()
    monkeypatch.setattr(settings, "environment", "production")

    with pytest.raises(RuntimeError, match="contains synthetic demo data"):
        refuse_seeded_production_database(db_session)


def test_bootstrap_creates_one_configured_administrator(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "initial_admin_name", " First Administrator ")
    monkeypatch.setattr(settings, "initial_admin_email", "  ADMIN@example.com ")
    monkeypatch.setattr(settings, "initial_admin_password", "A-Long-Initial-Password-123!")

    bootstrap_initial_admin(db_session)
    bootstrap_initial_admin(db_session)

    administrator = db_session.query(User).filter(User.role == Role.ADMIN).one()
    assert administrator.name == "First Administrator"
    assert administrator.email == "admin@example.com"
    assert administrator.college_id is None
    assert verify_password("A-Long-Initial-Password-123!", administrator.password_hash)
    assert db_session.query(User).count() == 1


def test_local_admin_setup_rejects_a_short_password(db_session: Session) -> None:
    with pytest.raises(ValueError, match="at least 14 characters"):
        create_initial_admin(db_session, "Administrator", "admin@example.com", "too-short")

    assert db_session.query(User).count() == 0


def test_production_requires_a_bootstrap_administrator_on_an_empty_database(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "initial_admin_name", None)
    monkeypatch.setattr(settings, "initial_admin_email", None)
    monkeypatch.setattr(settings, "initial_admin_password", None)

    with pytest.raises(RuntimeError, match="No administrator exists"):
        bootstrap_initial_admin(db_session)
