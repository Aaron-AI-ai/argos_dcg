"""Monotonic SQLite schema migrations."""

from __future__ import annotations

import sqlite3
from importlib.resources import files

LATEST_SCHEMA_VERSION = 1


def apply_migrations(connection: sqlite3.Connection) -> None:
    schema = files("argos_dcg.adapters.storage.schema").joinpath("001_initial.sql").read_text()
    connection.executescript(schema)
    row = connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
    if row is None or row[0] != LATEST_SCHEMA_VERSION:
        raise sqlite3.DatabaseError("schema migration did not reach the expected version")
