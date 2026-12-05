import argparse
from getpass import getpass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database.connection import engine
from app.models.enums import RoleName, UserStatus
from app.models.identity import Role, User
from app.schemas.auth import normalize_vietnam_phone


def create_admin() -> None:
    full_name = input("Admin full name: ").strip()
    if not full_name or len(full_name) > 150:
        raise ValueError("Admin name must contain 1 to 150 characters.")

    phone = normalize_vietnam_phone(input("Admin phone: "))
    password = getpass("Admin password (minimum 12 characters): ")
    confirmation = getpass("Confirm admin password: ")
    if len(password) < 12 or len(password) > 128:
        raise ValueError("Admin password must contain 12 to 128 characters.")
    if password != confirmation:
        raise ValueError("Passwords do not match.")

    with Session(engine) as db:
        if db.scalar(select(User.id).where(User.phone == phone)) is not None:
            raise ValueError("An account with this phone number already exists.")
        admin_role = db.scalar(select(Role).where(Role.name == RoleName.ADMIN))
        if admin_role is None:
            raise RuntimeError("The ADMIN role is missing. Run database migrations first.")
        admin = User(
            full_name=full_name,
            phone=phone,
            password_hash=hash_password(password),
            status=UserStatus.ACTIVE,
            roles=[admin_role],
        )
        db.add(admin)
        db.commit()
    print(f"Admin account created for {phone}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fudy backend administration commands.")
    parser.add_argument("command", choices=["create-admin"])
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin()


if __name__ == "__main__":
    main()
