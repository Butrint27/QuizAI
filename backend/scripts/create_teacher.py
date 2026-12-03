"""Explicit local teacher provisioning; never public registration or default passwords."""

import getpass
from uuid import uuid4

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import DatabaseConflict, DatabaseUnavailable
from app.core.security import hash_password
from app.db.session import transaction
from app.modules.audit.models import AuditLog
from app.modules.users.models import User


def main():
    try:
        first = input("First name: ").strip()
        last = input("Last name: ").strip()
        email = str(
            TypeAdapter(EmailStr).validate_python(input("Email: ").strip().lower())
        )
        password = getpass.getpass("Password (12–128 characters): ")
        confirmation = getpass.getpass("Confirm password: ")
        if (
            not first
            or not last
            or len(first) > 100
            or len(last) > 100
            or not 12 <= len(password) <= 128
            or password != confirmation
        ):
            print("Invalid names or password confirmation. No account created.")
            return 1
        with transaction() as session:
            user_id = uuid4()
            with session.begin_nested():
                session.add(
                    User(
                        id=user_id,
                        first_name=first,
                        last_name=last,
                        email=email,
                        password_hash=hash_password(password),
                        role="teacher",
                    )
                )
                session.flush()
                session.add(
                    AuditLog(
                        actor_id=user_id,
                        action="teacher_created",
                        resource_type="user",
                        resource_id=user_id,
                        details={},
                    )
                )
        print("Teacher account created.")
        return 0
    except (ValidationError, IntegrityError, DatabaseUnavailable, DatabaseConflict):
        print(
            "Teacher creation failed. Check input, email uniqueness and database readiness. Secrets withheld."
        )
        return 1
    except (KeyboardInterrupt, EOFError):
        print("Teacher creation cancelled.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
