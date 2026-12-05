"""Writes the tables, columns and foreign keys of the PRIDE models to JSON for erd_a0.py.

    cd prototype/backend && .venv/bin/python ../docs/export_schema.py ../docs/schema.json
"""
import json
import sys

from sqlalchemy.dialects import mysql

from app.db import Base
import app.models  # noqa: F401  registers the tables

out = {}
for t in Base.metadata.sorted_tables:
    single_unique = {c.name for uc in t.constraints if type(uc).__name__ == "UniqueConstraint" and len(uc.columns) == 1 for c in uc.columns}
    out[t.name] = [{
        "name": c.name, "type": str(c.type.compile(dialect=mysql.dialect())),
        "pk": c.primary_key, "nullable": c.nullable and not c.primary_key,
        "unique": bool(c.unique) or c.name in single_unique,
        "fk": [f"{fk.column.table.name}.{fk.column.name}" for fk in c.foreign_keys],
    } for c in t.columns]
json.dump(out, open(sys.argv[1], "w"), indent=1)
print(f"{len(out)} tables written to {sys.argv[1]}")
