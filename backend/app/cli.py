import argparse

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User, UserRole


def main():
    parser = argparse.ArgumentParser(description="CreatorIQ account administration.")
    commands = parser.add_subparsers(dest="command", required=True)
    set_role = commands.add_parser("set-role", help="Change a registered user's role.")
    set_role.add_argument("email")
    set_role.add_argument("role", choices=[role.value for role in UserRole])
    check_admin = commands.add_parser("check-admin", help="Check administrator access for a registered user.")
    check_admin.add_argument("email")
    args = parser.parse_args()

    if args.command == "set-role":
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == args.email.strip().lower()))
            if user is None:
                parser.error("No account found for that email.")
            user.role = UserRole(args.role)
            db.commit()
            print("Updated " + user.email + " to role " + user.role.value + ".")
    elif args.command == "check-admin":
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == args.email.strip().lower()))
            if user is None:
                parser.error("No account found for that email.")
            print(f"{user.email}: {'administrator' if user.role == UserRole.ADMIN else user.role.value}")


if __name__ == "__main__":
    main()
