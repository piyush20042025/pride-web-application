"""Database connection.

Set DATABASE_URL to point at MySQL, for example
    mysql+pymysql://pride:secret@localhost:3306/pride?charset=utf8mb4
Without it, the prototype uses a local SQLite file so it runs anywhere.
"""
import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BASE_DIR = Path(__file__).resolve().parent.parent

# Read backend/.env if there is one (KEY=value lines). Settings already in the
# environment win, so the server's start script still decides there.
_env = BASE_DIR / ".env"
if _env.is_file():
    for _line in _env.read_text().splitlines():
        _k, _sep, _v = _line.strip().partition("=")
        if _sep and not _k.startswith("#"):
            os.environ.setdefault(_k.strip(), _v.strip())

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'pride.db'}")

# MySQL and MariaDB run each request at READ COMMITTED. At their default level MariaDB (11.6 and later)
# refuses an update to a row that another request changed a moment earlier (error 1020, "Record has
# changed since last read"), which fails requests that arrive together from the same user.
_sqlite = DATABASE_URL.startswith("sqlite")
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    **({"connect_args": {"check_same_thread": False}} if _sqlite else {"isolation_level": "READ COMMITTED"}),
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
