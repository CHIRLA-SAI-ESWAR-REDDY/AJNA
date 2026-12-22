"""Local operator command. Create a new staff identity without promoting existing accounts."""
import argparse
import asyncio
from getpass import getpass

from .database import connect_to_mongo, close_mongo_connection, create_indexes
from .models.user import UserRole
from .repositories.user_repo import user_repo


async def provision():
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=["admin", "evaluator"])
    args = parser.parse_args()
    email = input("Staff email: ").strip()
    name = input("Full name: ").strip()
    password = getpass("New password: ")
    if not name or "@" not in email or len(password) < 12 or len(password.encode()) > 72:
        parser.error("Provide name, email and password of 12+ characters up to 72 bytes.")
    if password != getpass("Repeat password: "):
        parser.error("Passwords differ.")
    try:
        await connect_to_mongo()
        await create_indexes()
        await user_repo.create_user(email, password, name, UserRole(args.role))
        print("Staff account created.")
    finally:
        await close_mongo_connection()


if __name__ == "__main__":
    asyncio.run(provision())
