"""Extraction HTML / PDF / Image OCR (si Tesseract disponible) / saisie manuelle.

Les passages non structurés restent explicitement marqués comme des extraits (`record_type='excerpt'`).
"""
import io
import json
import re
import shutil
from bs4 import BeautifulSoup

MAX_RECORDS = 60
MAX_TEXT = 1800


def ocr_available():
    """Indique si l'OCR local (pytesseract + binaire Tesseract) est réellement installé."""
    if shutil.which("tesseract") is None:
        return False
    try:
        import pytesseract  # noqa: F401
        return True
    except ImportError:
        return False


def _text(value):
    if isinstance(value, list):
        return " ; ".join(_text(x) for x in value if x is not None)
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", BeautifulSoup(value, "html.parser").get_text(" ", strip=True)).strip()


def _record(name, description, url, kind, record_type="dish", page=None):
    return {
        "plat": name[:160],
        "description": description[:MAX_TEXT],
        "source_url": url,
        "source_kind": kind,
        "record_type": record_type,
        "page": page,
    }


def _walk_json(obj, depth=0):
    if depth > 20:
        return
    if isinstance(obj, dict):
        types = obj.get("@type", [])
        if isinstance(types, str):
            types = [types]
        if isinstance(types, list) and any(str(t).rsplit("/", 1)[-1] == "MenuItem" for t in types):
            yield obj
        for val in obj.values():
            yield from _walk_json(val, depth + 1)
    elif isinstance(obj, list):
        for val in obj:
            yield from _walk_json(val, depth + 1)


def _chunks(text, maxlen=1500):
    """Découpe en passages contigus ; aucun ingrédient n'est associé à un plat inventé."""
    buf = ""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        for start in range(0, len(line), maxlen):
            part = line[start:start + maxlen]
            if buf and len(buf) + len(part) + 1 > maxlen:
                yield buf
                buf = ""
            buf = (buf + "\n" + part).strip()
    if buf:
        yield buf


def extract_html(html, url, assume_menu=False):
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    seen = set()

    def add(name, description, kind):
        key = (name.casefold(), description.casefold())
        if name and key not in seen and len(rows) < MAX_RECORDS:
            rows.append(_record(name, description, url, kind))
            seen.add(key)

    # 1. JSON-LD Schema.org MenuItem
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            raw = script.string or script.get_text()
            data = json.loads(raw)
        except (ValueError, TypeError, RecursionError):
            continue
        for item in _walk_json(data):
            desc = _text(item.get("description"))
            add(_text(item.get("name")), desc, "html_structured")

    # 2. Microdata & blocs CSS sémantiques de plats (exclut nav/header/footer)
    for element in soup.select(
        '[itemtype$="/MenuItem"], [itemtype$="#MenuItem"], .dish-item, .food-item, .menu-dish, .menu-item'
    ):
        if element.find_parent(["nav", "header", "footer"]):
            continue
        name = element.select_one('[itemprop="name"], .dish-name, .menu-item-name, h2, h3, h4')
        desc = element.select_one('[itemprop="description"], .description, .dish-description, p')
        if name:
            add(
                _text(name.get_text(" ", strip=True)),
                _text(desc.get_text(" ", strip=True)) if desc else "",
                "html_structured",
            )

    # 3. Listes de définitions <dl><dt>Plat</dt><dd>Description</dd></dl> (si page menu)
    if not rows and assume_menu:
        for dl in soup.find_all("dl"):
            if dl.find_parent(["nav", "header", "footer"]):
                continue
            for dt in dl.find_all("dt"):
                dd = dt.find_next_sibling("dd")
                if dd:
                    add(_text(dt.get_text(" ", strip=True)), _text(dd.get_text(" ", strip=True)), "html_structured")

    if rows:
        return rows[:MAX_RECORDS]

    # On ne transforme pas une page d'accueil quelconque en faux menu.
    if not assume_menu:
        return []
    for node in soup.select("script, style, nav, header, footer, aside, noscript, form"):
        node.decompose()
    main = soup.select_one("main, article, [role='main']") or soup.body or soup
    text = main.get_text("\n", strip=True)
    return [
        _record(f"Extrait HTML {i}", chunk, url, "html_excerpt", "excerpt")
        for i, chunk in enumerate(_chunks(text), 1)
        if chunk
    ][:MAX_RECORDS]


def extract_pdf(body, url, max_pages=15):
    import pymupdf

    rows = []
    with pymupdf.open(stream=body, filetype="pdf") as document:
        if document.needs_pass:
            return []
        for i, page in enumerate(document):
            if i >= max_pages or len(rows) >= MAX_RECORDS:
                break
            text = page.get_text("text", sort=True)
            for j, chunk in enumerate(_chunks(text), 1):
                rows.append(_record(f"Extrait PDF p. {i + 1} · {j}", chunk, url, "pdf_excerpt", "excerpt", i + 1))
                if len(rows) >= MAX_RECORDS:
                    break
    return rows


def extract_image_ocr(body, url):
    """Tente l'OCR local sur une image de menu si Tesseract et pytesseract sont disponibles."""
    if not ocr_available():
        return []
    import pytesseract
    from PIL import Image

    with Image.open(io.BytesIO(body)) as img:
        text = pytesseract.image_to_string(img, lang="fra+eng")
    return [
        _record(f"Extrait OCR {i}", chunk, url, "ocr_excerpt", "excerpt")
        for i, chunk in enumerate(_chunks(text), 1)
        if chunk
    ][:MAX_RECORDS]


def extract_document(document, assume_menu=False):
    ctype = (document.content_type or "").lower()
    if "pdf" in ctype or document.body[:5] == b"%PDF-":
        return extract_pdf(document.body, document.url)
    if "image/" in ctype or document.body[:4] in (b"\x89PNG", b"\xff\xd8\xff\xe0", b"\xff\xd8\xff\xe1"):
        return extract_image_ocr(document.body, document.url)
    if "html" in ctype or document.body.lstrip()[:20].lower().startswith((b"<!doctype", b"<html")):
        return extract_html(document.body, document.url, assume_menu)
    return []


def extract_manual(text):
    """Entrée volontaire : 'Plat | description' ; les autres lignes sont des extraits."""
    rows = []
    for line in str(text or "").splitlines():
        if len(rows) >= MAX_RECORDS:
            break
        line = line.strip()
        if not line:
            continue
        if "|" in line:
            name, desc = line.split("|", 1)
            if name.strip() and desc.strip():
                rows.append(_record(name.strip(), desc.strip(), None, "manual"))
                continue
        rows.append(_record(f"Extrait saisi {len(rows) + 1}", line, None, "manual", "excerpt"))
        if len(rows) >= MAX_RECORDS:
            break
    return rows[:MAX_RECORDS]
