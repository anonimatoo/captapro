import csv
import io
import json
from html.parser import HTMLParser

from .listings import LABELS, import_csv


class StructuredData(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type") == "application/ld+json":
            self.active = True

    def handle_data(self, data):
        if self.active:
            self.scripts.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False


def records(document):
    roots = document if isinstance(document, list) else [document]
    for root in roots:
        if not isinstance(root, dict):
            continue
        yield root
        if isinstance(root.get("@graph"), list):
            yield from (node for node in root["@graph"] if isinstance(node, dict))


def scalar(value):
    return str(value) if isinstance(value, (str, int, float)) else ""


def import_page(db, content, source, permission, purpose):
    if purpose not in {"Venda", "Locação"}:
        raise ValueError("Selecione a finalidade da página.")
    parser = StructuredData()
    parser.feed(content)
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerow(LABELS)
    count = 0
    for script in parser.scripts:
        try:
            document = json.loads(script)
        except (ValueError, RecursionError):
            continue
        for node in records(document):
            types = node.get("@type")
            types = types if isinstance(types, list) else [types]
            if not any(value in {"RealEstateListing", "https://schema.org/RealEstateListing"} for value in types if isinstance(value, str)):
                continue
            offer = node.get("offers")
            if not isinstance(offer, dict) or offer.get("priceCurrency") != "BRL":
                raise ValueError("O anúncio HTML deve informar uma oferta em BRL no JSON-LD.")
            house = node.get("mainEntity") or offer.get("itemOffered") or {}
            if not isinstance(house, dict):
                raise ValueError("Imóvel ausente no JSON-LD.")
            address = house.get("address") or node.get("address") or {}
            if not isinstance(address, dict):
                raise ValueError("Endereço não estruturado.")
            writer.writerow([
                scalar(node.get("url") or offer.get("url")), scalar(node.get("name") or house.get("name")),
                scalar(address.get("addressRegion")).removeprefix("BR-").upper(),
                scalar(address.get("addressLocality")), scalar(address.get("addressNeighborhood")),
                scalar(house.get("@type")), purpose, scalar(offer.get("price")),
                scalar(node.get("description") or house.get("description")),
            ])
            count += 1
    if not count:
        raise ValueError("Nenhum RealEstateListing em JSON-LD encontrado no arquivo HTML.")
    return import_csv(db, output.getvalue(), source, permission)
