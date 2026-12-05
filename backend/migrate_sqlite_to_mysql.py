"""Copy every table and row from pride.db (SQLite) into MySQL / MariaDB."""
import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect, select, text

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from app import models  # noqa: E402,F401
from app.db import Base  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=str(HERE / "pride.db"))
    ap.add_argument("--dest", default=os.getenv("DATABASE_URL", ""))
    ap.add_argument("--force", action="store_true", help="empty destination tables first")
    ap.add_argument("--batch", type=int, default=500)
    a = ap.parse_args()

    if not a.dest or a.dest.startswith("sqlite"):
        print("Give the MySQL address with --dest mysql+pymysql://user:password@host:3306/dbname?charset=utf8mb4")
        return 2
    if not Path(a.source).is_file():
        print(f"SQLite file not found: {a.source}")
        return 2

    src = create_engine(f"sqlite:///{a.source}")
    dst = create_engine(a.dest, pool_pre_ping=True, isolation_level="READ COMMITTED")

    Base.metadata.create_all(dst)
    tables = Base.metadata.sorted_tables
    src_tables = set(inspect(src).get_table_names())

    with dst.connect() as c:
        busy = [t.name for t in tables if c.execute(select(text("1")).select_from(t).limit(1)).first()]
    if busy and not a.force:
        print("The MySQL database already has rows in: " + ", ".join(busy))
        print("Run again with --force to empty them first.")
        return 1

    is_mysql = dst.dialect.name in ("mysql", "mariadb")
    with src.connect() as s, dst.begin() as d:
        if is_mysql:
            d.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        if busy:
            for t in reversed(tables):
                d.execute(t.delete())
        for t in tables:
            if t.name not in src_tables:
                continue
            have = {c["name"] for c in inspect(src).get_columns(t.name)}
            cols = [c for c in t.columns if c.name in have]
            rows = s.execute(select(*cols)).mappings().all()
            for i in range(0, len(rows), a.batch):
                d.execute(t.insert(), [dict(r) for r in rows[i:i + a.batch]])
        if is_mysql:
            d.execute(text("SET FOREIGN_KEY_CHECKS=1"))

    print(f"{'table':22} {'sqlite':>8} {'mysql':>8}")
    bad = 0
    with src.connect() as s, dst.connect() as d:
        for t in tables:
            n_src = s.execute(text(f'SELECT COUNT(*) FROM "{t.name}"')).scalar() if t.name in src_tables else 0
            n_dst = d.execute(select(text("COUNT(*)")).select_from(t)).scalar()
            flag = "" if n_src == n_dst else "   <-- MISMATCH"
            bad += n_src != n_dst
            print(f"{t.name:22} {n_src:>8} {n_dst:>8}{flag}")
    print("\nDone. Every table matches." if not bad else f"\n{bad} table(s) do not match.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())