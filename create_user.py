"""Run once to create a login: python create_user.py"""
import secrets
from getpass import getpass

from sqlalchemy.orm import Session

from main import User, engine, hash_password

username = input("Username: ").strip()
password = getpass("Password (hidden while you type): ")
if not username or len(password) < 8:
    raise SystemExit("Enter a username and a password of at least 8 characters.")

salt = secrets.token_hex(16)
with Session(engine) as db:
    db.add(User(username=username, salt=salt, password_hash=hash_password(password, salt)))
    db.commit()
print("User created.")