"""Recherche d'un menu sur les liens fournis par OpenStreetMap, puis sur le site officiel."""
import re
from urllib.parse import urldefrag, urljoin, urlsplit
from bs4 import BeautifulSoup

MENU_PATTERN = re.compile(
    r"\b(menu|menus|carte|cartes|la carte|food menu|food card|nos plats|dishes|speisekarte|menu du jour|menu restaurant|menu\.pdf|منيو|القائمة)\b",
    re.I,
)
EXCLUDE = re.compile(
    r"(navigation|main-menu|mobile-menu|menu-toggle|burger-menu|login|signin|privacy|cookies|terms|booking|reservation|réservation|contact|career|emploi|facebook\.com|instagram\.com|twitter\.com|tiktok\.com|linkedin\.com)",
    re.I,
)


def menu_links(html, base_url, limit=3):
    """Repère et classe les liens de carte/menu dans le HTML (PDF officiels prioritaires)."""
    soup = BeautifulSoup(html, "html.parser")
    base_netloc = urlsplit(base_url).netloc.lower()
    base_clean = urldefrag(base_url).url
    found = {}
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        url = urldefrag(urljoin(base_url, href)).url
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https"):
            continue
        if url == base_clean:
            continue
        text = a.get_text(" ", strip=True)
        alt_text = " ".join(img.get("alt", "") for img in a.find_all("img"))
        haystack = f"{text} {alt_text} {parsed.path}"
        if EXCLUDE.search(haystack) or EXCLUDE.search(parsed.netloc):
            continue
        if not MENU_PATTERN.search(haystack.replace("_", " ").replace("-", " ")):
            continue
        weight = 4 if parsed.path.lower().endswith(".pdf") else 2
        weight += 2 if parsed.netloc.lower() == base_netloc else 0
        weight += 1 if MENU_PATTERN.search(f"{text} {alt_text}") else 0
        found[url] = max(found.get(url, 0), weight)
    return sorted(found, key=lambda u: (-found[u], u))[:limit]
