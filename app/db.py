import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS = ["""
CREATE TABLE listings (
 id INTEGER PRIMARY KEY, url TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
 city TEXT NOT NULL, neighborhood TEXT NOT NULL, state TEXT NOT NULL,
 kind TEXT NOT NULL, purpose TEXT NOT NULL, price INTEGER NOT NULL CHECK(price >= 0),
 description TEXT NOT NULL, source TEXT NOT NULL, score INTEGER NOT NULL,
 category TEXT NOT NULL, evidence TEXT NOT NULL, favorite INTEGER NOT NULL DEFAULT 0,
 stage TEXT NOT NULL DEFAULT '', created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE prices (
 id INTEGER PRIMARY KEY, listing INTEGER NOT NULL REFERENCES listings(id),
 previous INTEGER NOT NULL, current INTEGER NOT NULL,
 created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE reviews (
 id INTEGER PRIMARY KEY, listing INTEGER NOT NULL REFERENCES listings(id),
 category TEXT NOT NULL, evidence TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE imports (
 id INTEGER PRIMARY KEY, source TEXT NOT NULL, permission TEXT NOT NULL,
 inserted INTEGER NOT NULL, updated INTEGER NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE admin (id INTEGER PRIMARY KEY CHECK(id = 1), password TEXT NOT NULL);
CREATE TABLE sessions (token TEXT PRIMARY KEY, expires INTEGER NOT NULL);
CREATE INDEX geography ON listings(state, city, neighborhood);
CREATE INDEX price_history ON prices(listing, created);
"""]


def path():
    return Path(os.getenv("CAPTA_DATA", "data")) / "capta.sqlite3"


@contextmanager
def connect():
    path().parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path(), timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def migrate():
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise RuntimeError("Banco de uma versão mais recente.")
        for index, migration in enumerate(MIGRATIONS[version:], version + 1):
            for statement in migration.strip().rstrip(";").split(";"):
                db.execute(statement)
            db.execute(f"PRAGMA user_version={index}")


if __name__ == "__main__":
    migrate()
