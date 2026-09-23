"""One-time script: create the first admin user in the database that
DATABASE_URL points to. The password is asked interactively and is never
stored in a file.

Run from the backend folder (venv active, DATABASE_URL set):
    python seed_admin.py
"""
import getpass
import sys

from sqlalchemy import inspect

from app.core.security import hash_password
from app.db.session import engine
from app.models.user import User

try:
    import app.models  # noqa: F401  (registers all models for relationships)
except Exception:
    pass

print(f"Target database host: {engine.url.host}")
if input("Continue? (yes/no): ").strip().lower() != "yes":
    sys.exit("Aborted.")

email = input("Admin email: ").strip().lower()
full_name = input("Full name [Admin]: ").strip() or "Admin"
password = getpass.getpass("Password (min 12 chars): ")
if len(password) < 12:
    sys.exit("Password too short (need at least 12 characters).")
if password != getpass.getpass("Confirm password: "):
    sys.exit("Passwords do not match.")

cols = {c.key for c in inspect(User).columns}
pw_col = next(
    (c for c in ("hashed_password", "password_hash", "password") if c in cols),
    None,
)
if pw_col is None:
    sys.exit(f"Could not find the password column. User columns: {sorted(cols)}")

data = {"email": email, pw_col: hash_password(password)}
if "full_name" in cols:
    data["full_name"] = full_name
if "role" in cols:
    data["role"] = "admin"
if "is_active" in cols:
    data["is_active"] = True

# Serverless Azure SQL can take up to a minute to wake from auto-pause, but the
# default login timeout is only ~15s. Use a longer one for this script.
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

long_engine = create_engine(
    engine.url, connect_args={"timeout": 90}, pool_pre_ping=True
)
print("Connecting (a paused database can take up to ~60s to wake up)...")

import time  # noqa: E402
from sqlalchemy import text  # noqa: E402

for attempt in range(1, 13):
    try:
        with long_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        break
    except Exception as exc:
        msg = str(exc)
        transient = (
            "40613", "not currently available", "258", "Login timeout",
            "11001", "No such host", "10054", "network-related",
        )
        if any(k in msg for k in transient):
            print(f"Not ready (database waking up or DNS/network hiccup), retrying ({attempt}/12)...")
            time.sleep(10)
            continue
        print(f"Failed: {exc}")
        sys.exit(1)
else:
    sys.exit("Could not connect after several tries. Check your internet/DNS and run again.")

db = sessionmaker(bind=long_engine)()
try:
    if db.query(User).filter(User.email == email).first():
        sys.exit("A user with this email already exists.")
    db.add(User(**data))
    db.commit()
    print(f"Admin user created: {email}")
except Exception as exc:
    db.rollback()
    print(f"Failed: {exc}")
    print(f"User columns: {sorted(cols)}")
    sys.exit(1)
finally:
    db.close()