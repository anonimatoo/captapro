import asyncio
import csv
import hashlib
import hmac
import io
import json
import logging
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook
from pydantic import BaseModel, Field
from reportlab.lib.pagesizes import landscape, A4
from reportlab.pdfgen import canvas

from .db import connect, migrate
from .pages import import_page
from .training import train as train_model
from .jobs import create as create_schedule, event as job_event, run_due
from .listings import CATEGORIES, DUPLICATE_IDS, STAGES, VIEW, filters, import_csv, normalize


@asynccontextmanager
async def lifespan(_app):
    migrate()
    stopped = asyncio.Event()

    async def work():
        while not stopped.is_set():
            try:
                await asyncio.to_thread(run_due)
            except Exception:
                logging.getLogger(__name__).exception("Falha no agendador local")
            try:
                await asyncio.wait_for(stopped.wait(), timeout=5)
            except TimeoutError:
                pass

    worker = asyncio.create_task(work())
    try:
        yield
    finally:
        stopped.set()
        await worker


app = FastAPI(title="CS CAPTA INTELLIGENCE PRO", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
LOCAL = {"127.0.0.1:8765", "localhost:8765", "testserver"}


@app.middleware("http")
async def local_boundary(request, next_call):
    host = request.headers.get("host")
    origin = request.headers.get("origin")
    if host not in LOCAL or (origin and origin != f"http://{host}"):
        return Response(status_code=403)
    if request.method not in {"GET", "HEAD"} and request.headers.get("sec-fetch-site") == "cross-site":
        return Response(status_code=403)
    length = request.headers.get("content-length")
    if request.method in {"POST", "PATCH"} and (not length or not length.isdecimal() or int(length) > 8_500_000):
        return Response(status_code=413)
    response = await next_call(request)
    response.headers.update({
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'",
    })
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


def database():
    with connect() as db:
        db.create_function("capta_normalize", 1, normalize, deterministic=True)
        yield db


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def authenticated(request: Request, db=Depends(database, scope="function")):
    token = request.cookies.get("capta_session", "")
    found = db.execute("SELECT 1 FROM sessions WHERE token=? AND expires>?", (digest(token), int(time.time()))).fetchone()
    if not found:
        raise HTTPException(401, "Acesso administrativo necessário.")
    return db


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


class Credential(BaseModel):
    password: str = Field(min_length=12, max_length=200)


@app.get("/api/health")
def health(db=Depends(database, scope="function")):
    return {"status": db.execute("PRAGMA quick_check(1)").fetchone()[0]}


@app.get("/api/setup")
def setup_status(db=Depends(database, scope="function")):
    return {"required": db.execute("SELECT 1 FROM admin").fetchone() is None}


@app.post("/api/setup")
@app.post("/api/login")
def login(body: Credential, request: Request, response: Response, db=Depends(database, scope="function")):
    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT password FROM admin").fetchone()
    if request.url.path.endswith("/setup"):
        if row:
            raise HTTPException(409, "Administrador já configurado.")
        salt = secrets.token_bytes(16)
        db.execute("INSERT INTO admin VALUES (1,?)", (salt.hex() + ":" + password_hash(body.password, salt),))
    else:
        if not row:
            raise HTTPException(401, "Configure o administrador.")
        salt, value = row[0].split(":")
        if not hmac.compare_digest(value, password_hash(body.password, bytes.fromhex(salt))):
            raise HTTPException(401, "Senha inválida.")
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires<=?", (int(time.time()),))
    db.execute("INSERT INTO sessions VALUES (?,?)", (digest(token), int(time.time()) + 28800))
    response.set_cookie("capta_session", token, httponly=True, samesite="strict", max_age=28800)
    return {"ok": True}


@app.post("/api/logout")
def logout(request: Request, response: Response, db=Depends(authenticated)):
    db.execute("DELETE FROM sessions WHERE token=?", (digest(request.cookies["capta_session"]),))
    response.delete_cookie("capta_session")
    return {"ok": True}


class Import(BaseModel):
    content: str = Field(max_length=2_000_000)
    source: str = Field(max_length=250)
    permission: str = Field(max_length=2000)
    format: str = "csv"
    purpose: str = ""


@app.post("/api/imports")
def ingest(body: Import, db=Depends(authenticated)):
    db.execute("BEGIN IMMEDIATE")
    try:
        if body.format == "csv":
            return import_csv(db, body.content, body.source, body.permission)
        if body.format == "html":
            return import_page(db, body.content, body.source, body.permission, body.purpose)
        raise ValueError("Formato de importação inválido.")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/imports")
def imports(db=Depends(authenticated)):
    return [dict(row) for row in db.execute("SELECT * FROM imports ORDER BY id DESC LIMIT 100")]


class Schedule(BaseModel):
    filename: str = Field(max_length=150)
    source: str = Field(max_length=250)
    permission: str = Field(max_length=2000)
    interval: int = Field(ge=5, le=10080)


@app.get("/api/schedules")
def schedules(db=Depends(authenticated)):
    jobs = [dict(row) for row in db.execute("SELECT id,filename,source,permission,interval,status,due,last_result FROM schedules ORDER BY id DESC")]
    events = [dict(row) for row in db.execute("SELECT * FROM job_events ORDER BY id DESC LIMIT 30")]
    return {"jobs": jobs, "events": events}


@app.post("/api/schedules")
def schedule(body: Schedule, db=Depends(authenticated)):
    try:
        return {"id": create_schedule(db, body.filename, body.source, body.permission, body.interval)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class JobAction(BaseModel):
    status: str


@app.patch("/api/schedules/{job}")
def schedule_status(job: int, body: JobAction, db=Depends(authenticated)):
    if body.status not in {"active", "paused", "cancelled"}:
        raise HTTPException(422, "Estado inválido.")
    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT status FROM schedules WHERE id=?", (job,)).fetchone()
    if row is None:
        raise HTTPException(404, "Agendamento não encontrado.")
    if row["status"] == "cancelled":
        raise HTTPException(409, "Este agendamento foi cancelado.")
    db.execute("UPDATE schedules SET status=?,due=? WHERE id=?", (body.status, int(time.time()), job))
    job_event(db, job, {"active": "Agendamento retomado.", "paused": "Agendamento pausado.",
                        "cancelled": "Agendamento cancelado."}[body.status])
    return {"status": body.status}


@app.get("/api/training")
def training_report(db=Depends(authenticated)):
    row = db.execute("SELECT report,created FROM training_reports ORDER BY id DESC LIMIT 1").fetchone()
    return {**json.loads(row["report"]), "created": row["created"]} if row else None


@app.post("/api/training")
def training(db=Depends(authenticated)):
    try:
        return train_model(db)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def selection(q: str = "", state: str = "", city: str = "", neighborhood: str = "", kind: str = "",
              purpose: str = "", category: str = "", favorite: bool = False, reduction: bool = False,
              portfolio: bool = False, minimum: int = Query(0, ge=0), maximum: int = Query(0, ge=0),
              days: int = Query(0, ge=0, le=3650), duplicates: bool = False):
    return filters(q, state, city, neighborhood, kind, purpose, category, favorite, reduction, portfolio, minimum, maximum, days, duplicates)


@app.get("/api/listings")
def listings(selection=Depends(selection), limit: int = Query(50, ge=1, le=200),
             offset: int = Query(0, ge=0), db=Depends(authenticated)):
    where, params = selection
    total = db.execute(VIEW + f"SELECT count(*) FROM data WHERE {where}", params).fetchone()[0]
    rows = db.execute(VIEW + f"SELECT * FROM data WHERE {where} ORDER BY id DESC LIMIT ? OFFSET ?", [*params, limit, offset])
    return {"total": total, "items": [dict(row) for row in rows]}


@app.get("/api/dashboard")
def dashboard(db=Depends(authenticated)):
    by_city = db.execute("SELECT city, state, count(*) AS total FROM listings GROUP BY state,city ORDER BY total DESC, city").fetchall()
    by_day = db.execute("SELECT date(created) AS day, count(*) AS total FROM listings WHERE created>=datetime('now','-7 days') GROUP BY day ORDER BY day").fetchall()
    counts = db.execute(VIEW + "SELECT effective, count(*) AS total FROM data GROUP BY effective").fetchall()
    options = {key: [row[0] for row in db.execute(f"SELECT DISTINCT {key} FROM listings ORDER BY {key}") if row[0]]
               for key in ("state", "city", "neighborhood", "kind", "purpose")}
    return {
        "cities": [dict(row) for row in by_city], "days": [dict(row) for row in by_day],
        "counts": {row["effective"]: row["total"] for row in counts}, "options": options,
        "duplicates": db.execute(f"SELECT count(*) FROM ({DUPLICATE_IDS})").fetchone()[0],
        "reductions": db.execute("SELECT count(DISTINCT listing) FROM prices WHERE current<previous").fetchone()[0],
        "today": db.execute("SELECT count(*) FROM listings WHERE created>=datetime('now','-1 day')").fetchone()[0],
        "latest": db.execute("SELECT max(created) FROM imports").fetchone()[0],
    }


@app.get("/api/listings/{listing}")
def detail(listing: int, db=Depends(authenticated)):
    row = db.execute(VIEW + "SELECT * FROM data WHERE id=?", (listing,)).fetchone()
    if not row:
        raise HTTPException(404, "Imóvel não encontrado.")
    return {
        **dict(row),
        "prices": [dict(p) for p in db.execute("SELECT * FROM prices WHERE listing=? ORDER BY id DESC", (listing,))],
        "reviews": [dict(p) for p in db.execute("SELECT * FROM reviews WHERE listing=? ORDER BY id DESC", (listing,))],
    }


class Update(BaseModel):
    favorite: bool | None = None
    stage: str | None = None
    category: str | None = None
    evidence: str = Field(default="", max_length=2000)
    identity_evidence: str = Field(default="", max_length=2000)
    title_evidence: str = Field(default="", max_length=2000)


@app.patch("/api/listings/{listing}")
def update(listing: int, body: Update, db=Depends(authenticated)):
    db.execute("BEGIN IMMEDIATE")
    detail(listing, db)
    if body.stage is not None:
        if body.stage not in STAGES:
            raise HTTPException(422, "Etapa inválida.")
        db.execute("UPDATE listings SET stage=? WHERE id=?", (body.stage, listing))
    if body.favorite is not None:
        db.execute("UPDATE listings SET favorite=? WHERE id=?", (body.favorite, listing))
    if body.category is not None:
        if body.category not in CATEGORIES or not body.evidence.strip():
            raise HTTPException(422, "Informe a classificação e a evidência da revisão.")
        identity, title = body.identity_evidence.strip(), body.title_evidence.strip()
        if body.category == "PROPRIETARIO_VERIFICADO" and (not identity or not title or normalize(identity) == normalize(title)):
            raise HTTPException(422, "Registre evidências distintas para identidade e titularidade.")
        db.execute("INSERT INTO reviews(listing,category,evidence,identity_evidence,title_evidence) VALUES (?,?,?,?,?)",
                   (listing, body.category, body.evidence.strip(), identity, title))
    return detail(listing, db)


def safe_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@app.get("/api/export/{format}")
def export(format: str, criteria=Depends(selection), db=Depends(authenticated)):
    where, params = criteria
    rows = db.execute(VIEW + f"SELECT title,state,city,neighborhood,kind,purpose,price,effective,url FROM data WHERE {where} ORDER BY id DESC", params)
    headers = ("Título", "UF", "Cidade", "Bairro", "Tipo", "Finalidade", "Preço (R$)", "Classificação", "URL")
    data = [[value / 100 if index == 6 else safe_cell(value) if format in {"csv", "xlsx"} else value
             for index, value in enumerate(row)] for row in rows]
    buffer = io.BytesIO()
    if format == "xlsx":
        workbook = Workbook(write_only=True)
        sheet = workbook.create_sheet("Imóveis")
        sheet.append(headers)
        for row in data:
            sheet.append(row)
        workbook.save(buffer)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif format == "pdf":
        pdf = canvas.Canvas(buffer, pagesize=landscape(A4))
        y = 0
        for line in [None, *data]:
            if y < 45:
                if y != 0:
                    pdf.showPage()
                y = 550
                pdf.setFont("Helvetica-Bold", 15)
                pdf.drawString(32, y, "CS CAPTA INTELLIGENCE PRO — Relatório de imóveis")
                y -= 32
                pdf.setFont("Helvetica", 10)
            if line:
                pdf.drawString(32, y, f"{line[0][:75]} | {line[2]}/{line[1]} | R$ {line[6]:,.2f} | {line[7]}"[:145])
                y -= 18
        pdf.save()
        media = "application/pdf"
    elif format == "json":
        buffer.write(json.dumps([dict(zip(headers, row)) for row in data], ensure_ascii=False).encode())
        media = "application/json"
    elif format == "csv":
        out = io.StringIO()
        writer = csv.writer(out, delimiter=";")
        writer.writerow(headers)
        writer.writerows(data)
        buffer.write(out.getvalue().encode("utf-8-sig"))
        media = "text/csv"
    else:
        raise HTTPException(404, "Formato indisponível.")
    return Response(buffer.getvalue(), media_type=media, headers={"Content-Disposition": f'attachment; filename="imoveis.{format}"'})


DIST = Path(__file__).resolve().parents[1] / "web" / "dist"
if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/")
def index():
    if not (DIST / "index.html").is_file():
        return Response("Compile o frontend com npm ci e npm run build em web/.", status_code=503)
    return FileResponse(DIST / "index.html")


@app.get("/app")
def app_redirect():
    return RedirectResponse("/")


@app.get("/costa.webp")
def coastline():
    return FileResponse(DIST / "costa.webp")


@app.get("/brasil.json")
def municipalities():
    return FileResponse(DIST / "brasil.json")
