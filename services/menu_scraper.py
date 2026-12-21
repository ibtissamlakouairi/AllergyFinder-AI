"""Orchestration de la recherche/extraction sans jamais inventer de plats."""
from datetime import datetime, timezone
import json
from pathlib import Path
from services.http_client import MenuClient, MenuFetchError
from services.menu_search import menu_links
from services.menu_extractor import extract_document, extract_manual, ocr_available

DEMO_PATH = Path(__file__).resolve().parents[1] / "data" / "menus_demo.json"


def _source(records, state, note, urls=None, kind="web", error_reason=None):
    return {
        "records": records,
        "state": state,
        "note": note,
        "urls": urls or [],
        "kind": kind,
        "error_reason": error_reason,
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def demo_menu(restaurant):
    if restaurant.get("source") != "demo":
        raise ValueError("Les menus fictifs ne sont pas utilisables pour un restaurant réel.")
    data = json.loads(DEMO_PATH.read_text(encoding="utf-8"))
    items = data.get(restaurant["id"], [])
    records = [
        {**d, "source_url": None, "source_kind": "demo", "record_type": "dish", "page": None}
        for d in items
    ]
    return _source(
        records,
        "available" if records else "unavailable",
        "Menu entièrement fictif, créé pour les tests et la démonstration.",
        kind="demo",
    )


def manual_menu(text):
    records = extract_manual(text)
    return _source(
        records,
        "available" if records else "unavailable",
        "Texte saisi manuellement par l'utilisateur, non vérifié.",
        kind="manual",
    )


def collect_menu(restaurant, override_url=None, client=None):
    if restaurant.get("source") == "demo":
        return demo_menu(restaurant)
    client = client or MenuClient()
    errors = []
    visited = set()
    sources = []

    def fetch(url, assume_menu=False):
        if not url or url in visited:
            return None, []
        visited.add(url)
        try:
            doc = client.fetch(url)
            visited.add(doc.url)
            records = extract_document(doc, assume_menu=assume_menu)
            if records:
                sources.append(doc.url)
            elif "image/" in (doc.content_type or "") and not ocr_available():
                errors.append("Menu au format image détecté, mais OCR (Tesseract) non installé.")
            elif "pdf" in (doc.content_type or "") and not records:
                errors.append("PDF sans couche textuelle (PDF scanné ou protégé ; OCR non installé).")
            return doc, records
        except (MenuFetchError, ValueError, RuntimeError, OSError) as exc:
            errors.append(str(exc))
            return None, []

    explicit = override_url or restaurant.get("menu_url")
    if explicit:
        doc, records = fetch(explicit, True)
        if records and any(r["record_type"] == "dish" for r in records):
            return _source(records, "available", "Menu structuré trouvé via un lien direct ; contenu non vérifié.", sources)
        if doc and "html" in doc.content_type:
            for link in menu_links(doc.body, doc.url, limit=2):
                _, linked = fetch(link, True)
                if linked:
                    return _source(linked, "available", "Menu trouvé via un lien de carte officiel.", sources)
        if records:
            return _source(records, "available", "Extraits de menu récupérés ; association aux plats non garantie.", sources)
        errors.append("Lien du menu sans texte exploitable (PDF scanné, image ou page dynamique possible).")
        if override_url:
            return _source([], "unavailable", " | ".join(dict.fromkeys(errors))[:500], error_reason="unextractable")

    website = restaurant.get("website")
    if website:
        doc, records = fetch(website, False)
        if records:
            return _source(records, "available", "Plats structurés trouvés sur le site officiel.", sources)
        if doc and "html" in doc.content_type:
            for link in menu_links(doc.body, doc.url, limit=3):
                _, linked = fetch(link, True)
                if linked:
                    return _source(linked, "available", "Menu repéré sur le site officiel du restaurant ; contenu non vérifié.", sources)
        errors.append("Aucun menu textuel identifié sur le site.")
        return _source([], "unavailable", " | ".join(dict.fromkeys(errors))[:500], error_reason="no_menu_found")

    if not explicit:
        errors.append("Aucun site web ni lien de menu fourni par OpenStreetMap.")
    return _source(
        [],
        "unavailable",
        " | ".join(dict.fromkeys(errors))[:500] or "Menu indisponible.",
        error_reason="no_website" if not website and not explicit else "unavailable",
    )
