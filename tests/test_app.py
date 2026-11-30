import io
import json

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.backup import backup, restore
from app.db import connect, migrate
from app.jobs import run_due
from app.listings import classify
from app.main import app

HEADER = "url;titulo;uf;cidade;bairro;tipo;finalidade;preco;descricao\n"
ROW = "https://example.test/a#origem;Apartamento de teste;SP;São Vicente;Itararé;Apartamento;Venda;500000;sou o proprietário\n"
PASSWORD = "temporary test password"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CAPTA_DATA", str(tmp_path / "data"))
    with TestClient(app) as client:
        yield client


def sign_in(client):
    assert client.post("/api/setup", json={"password": PASSWORD}).status_code == 200


def upload(client, text):
    return client.post("/api/imports", json={"content": text, "source": "Fixture de teste", "permission": "Registro de teste"})


def test_first_access_and_logout(client):
    assert client.get("/api/setup").json() == {"required": True}
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/listings").status_code == 401
    sign_in(client)
    assert client.post("/api/setup", json={"password": PASSWORD}).status_code == 409
    assert client.get("/api/listings").json()["total"] == 0
    assert "HttpOnly" in client.cookies.jar._cookies["testserver.local"]["/"]["capta_session"]._rest
    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/listings").status_code == 401
    assert client.post("/api/login", json={"password": "wrong test password"}).status_code == 401
    assert client.post("/api/login", json={"password": PASSWORD}).status_code == 200


def test_local_boundary(client):
    assert client.get("/api/setup", headers={"host": "example.test"}).status_code == 403
    assert client.post("/api/setup", headers={"origin": "https://example.test"}, json={"password": PASSWORD}).status_code == 403


def test_import_search_dashboard_and_history(client):
    sign_in(client)
    assert upload(client, HEADER + ROW).json() == {"inserted": 1, "updated": 0}
    assert upload(client, HEADER + ROW.replace("#origem", "#outra").replace("500000", "470000")).json() == {"inserted": 0, "updated": 1}
    data = client.get("/api/listings", params={"q": "sao vicente, itarare", "state": "SP", "reduction": True}).json()
    assert data["total"] == 1
    item = data["items"][0]
    assert item["effective"] == "PROPRIETARIO_DECLARADO"
    detail = client.get(f'/api/listings/{item["id"]}').json()
    assert detail["prices"][0]["current"] == 47_000_000
    assert client.get("/api/dashboard").json()["reductions"] == 1
    assert client.get("/api/listings?state=RJ").json()["total"] == 0


def test_invalid_batch_rolls_back(client):
    sign_in(client)
    assert upload(client, HEADER + ROW + ROW.replace("/a#", "/b#").replace("500000", "-20")).status_code == 422
    assert client.get("/api/listings").json()["total"] == 0
    assert client.get("/api/imports").json() == []


def test_manual_review_and_portfolio(client):
    sign_in(client)
    upload(client, HEADER + ROW)
    path = "/api/listings/1"
    rejected = client.patch(path, json={"category": "PROPRIETARIO_VERIFICADO", "evidence": "teste", "favorite": True})
    assert rejected.status_code == 422
    assert client.get(path).json()["favorite"] == 0
    result = client.patch(path, json={
        "category": "PROPRIETARIO_VERIFICADO", "evidence": "verificação de teste",
        "identity_evidence": "referência de identidade", "title_evidence": "referência de registro",
        "favorite": True, "stage": "Em análise",
    })
    assert result.status_code == 200
    assert client.get("/api/listings?favorite=true&portfolio=true").json()["total"] == 1
    upload(client, HEADER + ROW.replace("sou o proprietário", "CRECI"))
    assert client.get(path).json()["effective"] == "PROPRIETARIO_VERIFICADO"
    assert len(client.get(path).json()["reviews"]) == 1


def test_exports(client):
    sign_in(client)
    upload(client, HEADER + ROW.replace("Apartamento de teste", "=DADO"))
    assert "'=DADO" in client.get("/api/export/csv").text
    xlsx = load_workbook(io.BytesIO(client.get("/api/export/xlsx").content), read_only=True)
    assert next(xlsx.active.values)[0] == "Título"
    assert client.get("/api/export/pdf").content.startswith(b"%PDF")
    assert client.get("/api/export/json").json()[0]["Título"] == "=DADO"
    assert client.get("/api/export/json?state=BA").json() == []


def test_restore_backup(client, tmp_path):
    sign_in(client)
    upload(client, HEADER + ROW)
    target = tmp_path / "copy.sqlite3"
    backup(target)
    assert "sha256" in json.loads(target.with_suffix(".sqlite3.json").read_text())
    with connect() as db:
        db.execute("DELETE FROM listings")
    restore(target)
    assert client.get("/api/listings").status_code == 401
    assert client.post("/api/login", json={"password": PASSWORD}).status_code == 200
    assert client.get("/api/listings").json()["total"] == 1


@pytest.mark.parametrize(("text", "expected"), [
    ("Meu imóvel", "PROPRIETARIO_PROVAVEL"),
    ("Sou proprietário", "INDETERMINADO"),
    ("Sou a proprietária • CRECI", "AGUARDANDO_REVISAO"),
    ("Anúncio da imobiliária", "IMOBILIARIA"),
    ("CRECI", "CORRETOR"),
])
def test_rule_classification(text, expected):
    assert classify(text)[1] == expected


def test_scheduled_import_is_incremental_and_cancellable(client, tmp_path):
    sign_in(client)
    created = client.post("/api/schedules", json={"filename": "teste.csv", "source": "Teste", "permission": "Teste", "interval": 5})
    assert created.status_code == 200
    job = created.json()["id"]
    source = tmp_path / "data" / "inbox" / "teste.csv"
    source.write_text(HEADER + ROW, encoding="utf-8")
    run_due()
    assert client.get("/api/listings").json()["total"] == 1
    with connect() as db:
        db.execute("UPDATE schedules SET due=0")
    run_due()
    assert len(client.get("/api/imports").json()) == 1
    assert client.patch(f"/api/schedules/{job}", json={"status": "paused"}).status_code == 200
    assert client.patch(f"/api/schedules/{job}", json={"status": "active"}).status_code == 200
    assert client.patch(f"/api/schedules/{job}", json={"status": "cancelled"}).status_code == 200
    assert client.patch(f"/api/schedules/{job}", json={"status": "active"}).status_code == 409


def test_migrations_are_repeatable(client):
    migrate()
    migrate()
    with connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 4


def test_import_authorized_page_with_structured_data(client):
    sign_in(client)
    item = {
        "@type": "RealEstateListing", "url": "https://example.test/pagina", "name": "Página de teste",
        "offers": {"priceCurrency": "BRL", "price": 340000},
        "mainEntity": {"@type": "House", "address": {"addressRegion": "BR-SP", "addressLocality": "Santos"}},
    }
    content = '<script type="application/ld+json">' + json.dumps({"@graph": [item]}) + '</script>'
    payload = {"content": content, "format": "html", "purpose": "Venda", "source": "Teste", "permission": "Teste"}
    assert client.post("/api/imports", json=payload).json() == {"inserted": 1, "updated": 0}
    assert client.get("/api/listings?city=Santos").json()["total"] == 1
    payload["content"] = "<html>Sem dados</html>"
    assert client.post("/api/imports", json=payload).status_code == 422


def test_training_requires_reviewed_examples_and_records_metrics(client):
    sign_in(client)
    assert client.post("/api/training").status_code == 422
    variants = ("vista", "garagem", "jardim", "praia", "lago", "varanda", "terraço", "andar", "quintal", "sacada", "piscina", "suíte")
    batch = HEADER + "".join(
        ROW.replace("/a#", f"/treino-{label}-{index}#").replace("sou o proprietário", f"{label} imóvel com {word}")
        for label in ("dono", "corretor") for index, word in enumerate(variants)
    )
    assert upload(client, batch).status_code == 200
    with connect() as db:
        db.execute("""INSERT INTO reviews(listing,category,evidence)
                    SELECT id, CASE WHEN description LIKE 'dono%' THEN 'PROPRIETARIO_VERIFICADO'
                    ELSE 'CORRETOR' END, 'evidência de teste' FROM listings""")
    assert client.post("/api/training").status_code == 200
    report = client.get("/api/training").json()
    assert report["train"] + report["validation"] + report["test"] == 24
    assert sum(map(sum, report["matrix"])) == report["test"]


def test_duplicate_candidates_leave_original_listings_intact(client):
    sign_in(client)
    upload(client, HEADER + ROW + ROW.replace(".test/a", ".test/b") + ROW.replace(".test/a", ".test/c").replace("Itararé", "Centro"))
    assert client.get("/api/dashboard").json()["duplicates"] == 2
    assert client.get("/api/listings?duplicates=true").json()["total"] == 2
    assert client.get("/api/listings").json()["total"] == 3
