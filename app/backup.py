import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .db import MIGRATIONS, connect, path


def check(db):
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("Falha de integridade SQLite.")
    if db.execute("PRAGMA user_version").fetchone()[0] != len(MIGRATIONS):
        raise ValueError("Versão do banco incompatível.")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Falha de integridade referencial.")
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    if not {"listings", "prices", "reviews", "imports", "admin", "sessions", "schedules", "job_events", "training_reports"} <= names:
        raise ValueError("Esquema do backup inválido.")


def manifest(file):
    return file.with_suffix(file.suffix + ".json")


def checksum(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def backup(dst):
    if not path().is_file():
        raise ValueError("Banco operacional ausente.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if manifest(dst).exists():
        raise FileExistsError(manifest(dst))
    with dst.open("xb"):
        pass
    try:
        with connect() as source, closing(sqlite3.connect(dst)) as target:
            source.backup(target)
            target.execute("DELETE FROM sessions")
            target.commit()
            check(target)
            target.execute("PRAGMA journal_mode=DELETE")
        manifest(dst).write_text(json.dumps({
            "created": datetime.now(timezone.utc).isoformat(), "version": len(MIGRATIONS),
            "sha256": checksum(dst),
        }, indent=2), encoding="utf-8")
    except Exception:
        dst.unlink(missing_ok=True)
        manifest(dst).unlink(missing_ok=True)
        raise


def restore(src):
    if src.resolve() == path().resolve():
        raise ValueError("Escolha uma cópia separada do banco operacional.")
    expected = json.loads(manifest(src).read_text(encoding="utf-8"))
    if checksum(src) != expected["sha256"]:
        raise ValueError("O arquivo diverge do manifesto.")
    with closing(sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True)) as source:
        check(source)
        with connect() as target:
            source.backup(target)
            target.execute("DELETE FROM sessions")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=["backup", "restore"])
    cli.add_argument("file", type=Path)
    args = cli.parse_args()
    (backup if args.action == "backup" else restore)(args.file)
    print(args.file.resolve())


if __name__ == "__main__":
    main()
