"""Téléchargements limités et sécurisés de pages publiques (robots.txt, cache TTL, retries, SSRF guard)."""
from dataclasses import dataclass
import ipaddress
import os
import socket
import time
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
import requests

USER_AGENT = os.getenv(
    "APP_USER_AGENT",
    "AllergyFinderAI/2.0 (INPT Master Data and AI academic project)",
)
MAX_BYTES = int(os.getenv("MENU_MAX_BYTES", str(8 * 1024 * 1024)))
CONNECT_TIMEOUT = int(os.getenv("MENU_FETCH_TIMEOUT_CONNECT", "5"))
READ_TIMEOUT = int(os.getenv("MENU_FETCH_TIMEOUT_READ", "12"))
CACHE_TTL_SECONDS = 600


class MenuFetchError(Exception):
    """Échec de téléchargement ou source non exploitable."""


@dataclass
class Document:
    url: str
    body: bytes
    content_type: str


def public_url(url):
    """Évite les liens locaux, les identifiants intégrés et les ports arbitraires."""
    if not isinstance(url, str) or len(url) > 2048:
        raise MenuFetchError("Adresse de menu non valide.")
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError()
        if parsed.port not in (None, 80, 443):
            raise ValueError()
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        addresses = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
        if not addresses or not all(ipaddress.ip_address(info[4][0]).is_global for info in addresses):
            raise ValueError()
    except (ValueError, OSError) as exc:
        raise MenuFetchError("Adresse inaccessible ou non publique.") from exc
    return url


class MenuClient:
    """Vérifie robots.txt, suit au plus trois redirections, borne la taille et met en cache."""

    def __init__(self, cache_ttl=CACHE_TTL_SECONDS):
        self.robots_cache = {}
        self.last_request = {}
        self.delays = {}
        self._doc_cache = {}
        self.cache_ttl = cache_ttl

    def _download(self, url, max_bytes, obey_robots, retries=1):
        current_url = url
        for _ in range(4):
            current_url = public_url(current_url)
            parsed = urlsplit(current_url)
            origin = f"{parsed.scheme}://{parsed.netloc}"
            if obey_robots:
                self._check_robots(current_url)
            delay = max(0.35, self.delays.get(origin, 0))
            wait = delay - (time.monotonic() - self.last_request.get(origin, 0))
            if wait > 0:
                time.sleep(wait)
            self.last_request[origin] = time.monotonic()

            attempt = 0
            while True:
                try:
                    with requests.get(
                        current_url,
                        headers={
                            "User-Agent": USER_AGENT,
                            "Accept": "text/html,application/pdf,image/*;q=0.4,*/*;q=0.1",
                        },
                        timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
                        stream=True,
                        allow_redirects=False,
                    ) as r:
                        if r.status_code in (301, 302, 303, 307, 308):
                            location = r.headers.get("Location")
                            if not location:
                                raise MenuFetchError("Redirection sans adresse.")
                            current_url = urljoin(current_url, location)
                            break
                        if r.status_code == 429:
                            raise MenuFetchError("Le site limite les requêtes (429) ; réessayer plus tard.")
                        if r.status_code in (502, 503, 504) and attempt < retries:
                            attempt += 1
                            time.sleep(0.8 * attempt)
                            continue
                        if r.status_code >= 400:
                            return r.status_code, Document(current_url, b"", "")
                        total = 0
                        parts = []
                        started = time.monotonic()
                        for chunk in r.iter_content(chunk_size=32768):
                            total += len(chunk)
                            if total > max_bytes:
                                raise MenuFetchError("Document trop volumineux.")
                            if time.monotonic() - started > 20:
                                raise MenuFetchError("Téléchargement trop long.")
                            parts.append(chunk)
                        return (
                            r.status_code,
                            Document(current_url, b"".join(parts), r.headers.get("Content-Type", "").lower()),
                        )
                except requests.RequestException as exc:
                    if attempt < retries and isinstance(exc, (requests.Timeout, requests.ConnectionError)):
                        attempt += 1
                        time.sleep(0.6 * attempt)
                        continue
                    raise MenuFetchError(f"Échec réseau ({type(exc).__name__}).") from exc
            else:
                continue
        raise MenuFetchError("Trop de redirections.")

    def _check_robots(self, url):
        p = urlsplit(url)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in self.robots_cache:
            status, doc = self._download(origin + "/robots.txt", 256 * 1024, False, retries=0)
            if status in (404, 410):
                self.robots_cache[origin] = None
            elif status == 200:
                rp = RobotFileParser()
                rp.parse(doc.body.decode("utf-8", errors="replace").splitlines())
                self.robots_cache[origin] = rp
                delay = rp.crawl_delay("AllergyFinderAI") or rp.crawl_delay("*") or 0
                rate = rp.request_rate("AllergyFinderAI") or rp.request_rate("*")
                if rate and rate.requests > 0:
                    delay = max(delay, rate.seconds / rate.requests)
                self.delays[origin] = delay
            else:
                raise MenuFetchError(f"robots.txt non accessible ({status}) : collecte non effectuée.")
        rp = self.robots_cache[origin]
        if rp is not None and not rp.can_fetch("AllergyFinderAI", url):
            raise MenuFetchError("Collecte interdite par robots.txt.")
        if self.delays.get(origin, 0) > 10:
            raise MenuFetchError("Cadence demandée par le site trop lente pour ce prototype.")

    def fetch(self, url):
        now = time.monotonic()
        cached = self._doc_cache.get(url)
        if cached and now - cached[0] < self.cache_ttl:
            return cached[1]
        status, doc = self._download(url, MAX_BYTES, True)
        if status != 200:
            raise MenuFetchError(f"Page du menu indisponible (HTTP {status}).")
        self._doc_cache[url] = (now, doc)
        return doc
