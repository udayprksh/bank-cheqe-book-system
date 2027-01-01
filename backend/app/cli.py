"""Command line: python -m app.cli --help"""

import argparse
import getpass

from sqlalchemy.orm import Session

from app.application import branches, users
from app.config import get_settings
from app.domain.access import Role, UserStatus
from app.infrastructure.database import get_engine
from app.seed import seed_demo


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed-demo", help="add demo branches and users (development only)")
    create = commands.add_parser("create-user")
    create.add_argument("username")
    create.add_argument("full_name")
    create.add_argument("role", type=Role, choices=list(Role))
    create.add_argument("--branch", help="branch code, required for BRANCH")
    load = commands.add_parser("load-branches", help="add or update branches from a CSV file")
    load.add_argument("file", type=argparse.FileType(encoding="utf-8-sig"), help="- for stdin")
    status = commands.add_parser("set-status", help="activate, deactivate or lock a user")
    status.add_argument("username")
    status.add_argument("status", type=UserStatus, choices=list(UserStatus))
    args = parser.parse_args()

    if args.command == "seed-demo" and get_settings().app_env != "development":
        parser.error("seed-demo runs only when APP_ENV=development")

    with Session(get_engine()) as session, session.begin():
        try:
            if args.command == "seed-demo":
                seed_demo(session)
            elif args.command == "create-user":
                users.create_user(
                    session,
                    username=args.username,
                    full_name=args.full_name,
                    password=getpass.getpass("Password: "),
                    role=args.role,
                    branch_code=args.branch,
                )
            elif args.command == "load-branches":
                added, updated = branches.load(session, args.file)
                print(f"{added} added, {updated} updated")
            else:
                users.set_status(session, args.username, args.status)
        except ValueError as error:
            parser.error(str(error))
    print("Done")


if __name__ == "__main__":
    main()
