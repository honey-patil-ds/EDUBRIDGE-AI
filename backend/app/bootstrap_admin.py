import argparse
import getpass
import sys

from app.core.admin_setup import create_initial_admin
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.models.entities import AuditLog, Role, User


def main() -> int:
    if settings.environment.lower() == "production":
        print("Use the deployment secret store to bootstrap production administrators.", file=sys.stderr)
        return 1
    if settings.seed_demo_data:
        print("Disable SEED_DEMO_DATA before creating a real administrator.", file=sys.stderr)
        return 1

    parser = argparse.ArgumentParser(description="Create the first local EduBridge administrator.")
    parser.add_argument("--name", help="Administrator name")
    parser.add_argument("--email", help="Administrator email")
    args = parser.parse_args()

    name = (args.name or input("Administrator name: ")).strip()
    email = (args.email or input("Administrator email: ")).strip()
    password = getpass.getpass("Administrator password (14+ characters): ")
    confirmation = getpass.getpass("Confirm administrator password: ")
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
        return 1

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(AuditLog).filter(AuditLog.action == "DEMO_DATA_SEEDED").first():
            print("Refusing to add an administrator to a demo-seeded database; use a clean database.", file=sys.stderr)
            return 1
        if db.query(User).filter(User.role == Role.ADMIN).first():
            print("An administrator already exists.", file=sys.stderr)
            return 1
        create_initial_admin(db, name, email, password)
    except (RuntimeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    finally:
        db.close()

    print("Initial administrator created. Start the backend and sign in with that account.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
