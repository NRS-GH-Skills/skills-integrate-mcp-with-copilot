"""Provision a local teacher account without storing a plaintext password."""

import getpass
import hashlib
import json
import os
from pathlib import Path
import secrets


def main():
    path = Path(__file__).parent / "teachers.json"
    username = input("Teacher username: ").strip()
    if not username:
        raise ValueError("Username cannot be empty")
    password = getpass.getpass("Teacher password: ")
    if not password or password != getpass.getpass("Confirm password: "):
        raise ValueError("Passwords must be nonempty and match")

    if path.exists():
        with path.open(encoding="utf-8") as file:
            teachers = json.load(file)
        if not isinstance(teachers, dict):
            raise ValueError("Teacher credentials must be a JSON object")
    else:
        teachers = {}
    if username in teachers:
        raise ValueError("Teacher already exists")

    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    teachers[username] = {"salt": salt.hex(), "password_hash": password_hash.hex()}
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        json.dump(teachers, file, indent=2)
        file.write("\n")
    print("Teacher account created.")


if __name__ == "__main__":
    main()
