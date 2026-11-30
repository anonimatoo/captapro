import csv
import io
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit, urlunsplit

CATEGORIES = (
    "PROPRIETARIO_DECLARADO", "PROPRIETARIO_PROVAVEL", "PROPRIETARIO_VERIFICADO",
    "CORRETOR", "IMOBILIARIA", "INTERMEDIARIO", "INDETERMINADO", "AGUARDANDO_REVISAO",
)
STATES = set("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split())
STAGES = ("", "Novo", "Em análise", "Em negociação", "Concluído", "Descartado")
FIELDS = ("url", "title", "state", "city", "neighborhood", "kind", "purpose", "price", "description")
LABELS = ("url", "titulo", "uf", "cidade", "bairro", "tipo", "finalidade", "preco", "descricao")
RULES_VERSION = "1.0"


def normalize(value):
    return "".join(c for c in unicodedata.normalize("NFD", value.casefold()) if not unicodedata.combining(c))


def classify(description):
    value = normalize(description)
    declaration = re.search(r"\b(sou o proprietario|sou a proprietaria|direto com o proprietario|sou dono|sou dona)\b", value)
    broker = re.search(r"\b(creci|corretor responsavel|corretora responsavel)\b", value)
    company = re.search(r"\b(nossa imobiliaria|anuncio da imobiliaria)\b", value)
    likely = re.search(r"\b(meu apartamento|minha casa|meu imovel)\b", value)
    evidence = [match.group() for match in (declaration, broker, company, likely) if match]
    if (declaration or likely) and (broker or company):
        return 50, "AGUARDANDO_REVISAO", evidence
    if company:
        return 10, "IMOBILIARIA", evidence
    if broker:
        return 15, "CORRETOR", evidence
    if declaration:
        return 85, "PROPRIETARIO_DECLARADO", evidence
    if likely:
        return 65, "PROPRIETARIO_PROVAVEL", evidence
    return 50, "INDETERMINADO", evidence


def parse_row(row):
    data = dict(zip(FIELDS, (row[label].strip() for label in LABELS)))
    url = urlsplit(data["url"])
    if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
        raise ValueError("URL HTTP(S) inválida.")
    data["url"] = urlunsplit((url.scheme, url.netloc.lower(), url.path or "/", url.query, ""))
    if any(not data[field] for field in ("title", "state", "city", "kind", "purpose", "price")):
        raise ValueError("Campo obrigatório vazio.")
    if data["state"] not in STATES:
        raise ValueError("UF inválida.")
    raw_price = data["price"]
    number = Decimal(raw_price.replace(".", "").replace(",", ".") if "," in raw_price else raw_price)
    cents = number * 100
    if not cents.is_finite() or not 0 <= cents <= 10**13 or cents != cents.to_integral_value():
        raise ValueError("Preço inválido.")
    data["price"] = int(cents)
    return data


def import_csv(db, content, source, permission):
    if not source.strip() or not permission.strip():
        raise ValueError("Informe a fonte e a referência da autorização.")
    if len(content) > 2_000_000:
        raise ValueError("O CSV excede 2 MB.")
    try:
        sample = content.lstrip("\ufeff")
        rows = csv.DictReader(io.StringIO(sample), delimiter=";" if ";" in sample.partition("\n")[0] else ",")
        if not rows.fieldnames or len(set(rows.fieldnames)) != len(rows.fieldnames) or not set(LABELS).issubset(rows.fieldnames):
            raise ValueError("Colunas obrigatórias: " + ", ".join(LABELS))
        inserted = updated = 0
        for line, row in enumerate(rows, 2):
            try:
                item = parse_row(row)
            except (ValueError, AttributeError, InvalidOperation) as exc:
                raise ValueError(f"Linha {line}: {exc}") from exc
            old = db.execute("SELECT id, price FROM listings WHERE url=?", (item["url"],)).fetchone()
            if old and old["price"] != item["price"]:
                db.execute("INSERT INTO prices(listing,previous,current) VALUES(?,?,?)",
                           (old["id"], old["price"], item["price"]))
            score, category, evidence = classify(item["description"])
            item.update(source=source, score=score, category=category, evidence=json.dumps(evidence, ensure_ascii=False))
            columns = ", ".join(item)
            values = ", ".join(":" + field for field in item)
            assignments = ", ".join(f"{field}=excluded.{field}" for field in item if field != "url")
            db.execute(f"INSERT INTO listings({columns}) VALUES({values}) ON CONFLICT(url) DO UPDATE SET {assignments}, updated=CURRENT_TIMESTAMP", item)
            inserted += old is None
            updated += old is not None
        if not inserted and not updated:
            raise ValueError("O CSV está vazio.")
    except csv.Error as exc:
        raise ValueError(str(exc)) from exc
    db.execute("INSERT INTO imports(source,permission,inserted,updated) VALUES(?,?,?,?)",
               (source, permission, inserted, updated))
    return {"inserted": inserted, "updated": updated}


def filters(q="", state="", city="", neighborhood="", kind="", purpose="", category="", favorite=False,
            reduction=False, portfolio=False, minimum=0, maximum=0, days=0, duplicates=False):
    clauses, values = [], []
    for key, value in (("state", state), ("city", city), ("neighborhood", neighborhood),
                       ("kind", kind), ("purpose", purpose)):
        if value:
            clauses.append(f"{key}=?")
            values.append(value)
    if category == "owners":
        clauses.append("effective LIKE 'PROPRIETARIO_%'")
    elif category == "intermediaries":
        clauses.append("effective IN ('CORRETOR','IMOBILIARIA','INTERMEDIARIO')")
    elif category:
        clauses.append("effective=?")
        values.append(category)
    for term in (value.strip() for value in q.split(",", 9)):
        if term:
            clauses.append("instr(capta_normalize(title || ' ' || city || ' ' || neighborhood), ?) > 0")
            values.append(normalize(term))
    if favorite:
        clauses.append("favorite=1")
    if reduction:
        clauses.append("EXISTS (SELECT 1 FROM prices WHERE listing=data.id AND current<previous)")
    if portfolio:
        clauses.append("stage<>''")
    if duplicates:
        clauses.append("id IN (" + DUPLICATE_IDS + ")")
    if minimum:
        clauses.append("price>=?")
        values.append(minimum)
    if maximum:
        clauses.append("price<=?")
        values.append(maximum)
    if days:
        clauses.append("created>=datetime('now', ?)")
        values.append(f"-{days} days")
    return " AND ".join(clauses) or "1", values


VIEW = """WITH data AS (
 SELECT listings.*, COALESCE((SELECT category FROM reviews WHERE listing=listings.id ORDER BY id DESC LIMIT 1), listings.category) AS effective
 FROM listings
) """


DUPLICATE_IDS = """
WITH signatures AS (
    SELECT id, state, capta_normalize(city) AS city_key,
        capta_normalize(neighborhood) AS neighborhood_key,
        capta_normalize(title) AS title_key, capta_normalize(kind) AS kind_key,
        capta_normalize(purpose) AS purpose_key, price
    FROM listings WHERE neighborhood<>'' AND price>0
), groups AS (
    SELECT state, city_key, neighborhood_key, title_key, kind_key, purpose_key, price
    FROM signatures GROUP BY state, city_key, neighborhood_key, title_key, kind_key, purpose_key, price
    HAVING count(*) > 1
)
SELECT id FROM signatures JOIN groups USING
    (state, city_key, neighborhood_key, title_key, kind_key, purpose_key, price)
"""
