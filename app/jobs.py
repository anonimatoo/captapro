import hashlib
import re
import time

from .db import connect, path
from .listings import import_csv


def filename_is_valid(value):
    return re.fullmatch(r"[\w-][\w .-]{0,140}\.csv", value, flags=re.IGNORECASE) is not None


def event(db, job, message):
    db.execute("INSERT INTO job_events(job,message) VALUES (?,?)", (job, message))


def create(db, filename, source, permission, interval):
    if not filename_is_valid(filename) or not source.strip() or not permission.strip():
        raise ValueError("Informe o nome de um CSV na caixa de entrada, a fonte e a autorização.")
    path().with_name("inbox").mkdir(exist_ok=True)
    cursor = db.execute("INSERT INTO schedules(filename,source,permission,interval,due) VALUES (?,?,?,?,?)",
                        (filename, source, permission, interval, int(time.time())))
    event(db, cursor.lastrowid, "Agendamento criado.")
    return cursor.lastrowid


def run_due():
    # A transação serializa a execução e torna a importação e seu registro atômicos.
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        now = int(time.time())
        job = db.execute("SELECT * FROM schedules WHERE status='active' AND due<=? ORDER BY due,id LIMIT 1", (now,)).fetchone()
        if job is None:
            return
        folder = path().with_name("inbox").resolve()
        file = (folder / job["filename"]).resolve()
        digest = job["checksum"]
        db.execute("SAVEPOINT ingest")
        try:
            if file.parent != folder or not file.is_file():
                raise ValueError("Arquivo ausente na caixa de entrada.")
            with file.open("rb") as contents:
                data = contents.read(2_000_001)
            if len(data) > 2_000_000:
                raise ValueError("O CSV excede 2 MB.")
            new_digest = hashlib.sha256(data).hexdigest()
            if new_digest == digest:
                outcome = "Arquivo sem alterações."
            else:
                result = import_csv(db, data.decode("utf-8-sig"), job["source"], job["permission"])
                digest = new_digest
                outcome = f'{result["inserted"]} novos e {result["updated"]} atualizados.'
        except (OSError, ValueError) as exc:
            db.execute("ROLLBACK TO ingest")
            outcome = str(exc) if isinstance(exc, ValueError) else "Erro de leitura do arquivo."
        db.execute("RELEASE ingest")
        db.execute("UPDATE schedules SET due=?,checksum=?,last_result=? WHERE id=?",
                   (now + job["interval"] * 60, digest, outcome, job["id"]))
        event(db, job["id"], outcome)
