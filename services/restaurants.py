"""Recherche de restaurants à proximité via OpenStreetMap Overpass API (multi-miroirs, retries, déduplication)."""
import json
import logging
import math
import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
from services.geolocation import distance_km, validate_coordinates

logger = logging.getLogger(__name__)

OVERPASS_URL = os.getenv("OVERPASS_URL", "https://overpass.private.coffee/api/interpreter")
OVERPASS_FALLBACKS = [
    OVERPASS_URL,
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
DATA = Path(__file__).resolve().parents[1] / "data" / "restaurants_demo.json"
MAX_RESULTS = 30
DUPLICATE_DISTANCE_KM = 0.035  # 35 m pour fusionner node + way d'un même restaurant


class RestaurantSearchError(Exception):
    pass


def safe_url(value):
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    if value.lower().startswith("www."):
        value = "https://" + value
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme.lower() in ("http", "https")
            and parsed.hostname
            and not parsed.username
            and not parsed.password
        ):
            return value
    except ValueError:
        pass
    return None


def validate_radius(radius_m):
    radius = int(radius_m)
    if not 250 <= radius <= 5000:
        raise ValueError("Le rayon doit être compris entre 250 et 5 000 m.")
    return radius


def create_query(latitude, longitude, radius_m, include_cafes=False):
    lat, lon = validate_coordinates(latitude, longitude)
    radius = validate_radius(radius_m)
    if include_cafes:
        selector = 'nwr["amenity"~"^(restaurant|cafe|fast_food)$"]'
    else:
        selector = 'nwr["amenity"="restaurant"]'
    return f"""[out:json][timeout:25];
{selector}(around:{radius},{lat:.7f},{lon:.7f});
out center;"""


def _norm_name(name):
    return re.sub(r"[^a-z0-9]+", " ", str(name or "").casefold()).strip()


def _restaurant(
    id_,
    name,
    lat,
    lon,
    origin,
    cuisine=None,
    website=None,
    menu_url=None,
    address=None,
    source="openstreetmap",
    phone=None,
    opening_hours=None,
    amenity="restaurant",
    diet_vegetarian=None,
    diet_vegan=None,
):
    return {
        "id": id_,
        "name": name,
        "latitude": lat,
        "longitude": lon,
        "distance_km": round(distance_km(*origin, lat, lon), 3),
        "cuisine": cuisine or "Non renseignée",
        "website": safe_url(website),
        "menu_url": safe_url(menu_url),
        "address": address or "Non renseignée",
        "phone": phone or None,
        "opening_hours": opening_hours or None,
        "amenity": amenity or "restaurant",
        "diet_vegetarian": diet_vegetarian,
        "diet_vegan": diet_vegan,
        "source": source,
        # Contrat avec la phase 2 : aucun menu ni résultat NLP n'est inventé.
        "menu": [],
        "analysis_status": "not_analyzed",
        "recommendation_score": None,
    }


def parse_overpass(payload, latitude, longitude, radius_m, limit=MAX_RESULTS):
    origin = validate_coordinates(latitude, longitude)
    radius = validate_radius(radius_m)
    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
        raise RestaurantSearchError("Réponse Overpass inattendue.")
    results = []
    seen_ids = set()
    # Pour fusionner des doublons OSM (node + way du même établissement à < 35 m)
    seen_places = []

    for element in payload["elements"]:
        if not isinstance(element, dict):
            continue
        tags = element.get("tags") or {}
        if not isinstance(tags, dict):
            continue
        kind = element.get("type")
        if kind not in ("node", "way", "relation") or element.get("id") is None:
            continue
        key = f"{kind}/{element['id']}"
        if key in seen_ids:
            continue
        point = element.get("center") or element
        try:
            lat, lon = validate_coordinates(point["lat"], point["lon"])
        except (ValueError, TypeError, KeyError):
            continue
        if distance_km(*origin, lat, lon) > radius / 1000.0 + 0.1:
            continue

        street = " ".join(str(tags.get(k, "")) for k in ("addr:housenumber", "addr:street")).strip()
        address = ", ".join(s for s in (street, str(tags.get("addr:city", ""))) if s)
        name = str(tags.get("name") or "Restaurant sans nom").strip()
        norm_n = _norm_name(name)
        website = tags.get("website") or tags.get("contact:website")
        menu_url = tags.get("menu") or tags.get("menu:url")

        # Déduplication par nom identique + proximité (< 35 m) : conserve l'entrée la plus complète
        duplicate_idx = None
        if norm_n and norm_n != "restaurant sans nom":
            for idx, (existing_norm, ex_lat, ex_lon) in enumerate(seen_places):
                if existing_norm == norm_n and distance_km(ex_lat, ex_lon, lat, lon) <= DUPLICATE_DISTANCE_KM:
                    duplicate_idx = idx
                    break

        candidate = _restaurant(
            key,
            name,
            lat,
            lon,
            origin,
            cuisine=str(tags.get("cuisine", "")).replace(";", ", ").replace("_", " "),
            website=website,
            menu_url=menu_url,
            address=address,
            phone=tags.get("phone") or tags.get("contact:phone"),
            opening_hours=tags.get("opening_hours"),
            amenity=tags.get("amenity") or "restaurant",
            diet_vegetarian=tags.get("diet:vegetarian"),
            diet_vegan=tags.get("diet:vegan"),
        )

        if duplicate_idx is not None:
            prev = results[duplicate_idx]
            prev_richness = sum(bool(prev.get(f)) for f in ("website", "menu_url", "phone", "opening_hours")) + (prev["address"] != "Non renseignée")
            cand_richness = sum(bool(candidate.get(f)) for f in ("website", "menu_url", "phone", "opening_hours")) + (candidate["address"] != "Non renseignée")
            if cand_richness > prev_richness:
                results[duplicate_idx] = candidate
                seen_places[duplicate_idx] = (norm_n, lat, lon)
            seen_ids.add(key)
            continue

        results.append(candidate)
        seen_ids.add(key)
        seen_places.append((norm_n, lat, lon))

    return sorted(results, key=lambda r: (r["distance_km"], r["name"]))[:limit]


def _search_nominatim_fallback(latitude, longitude, radius_m, include_cafes=False, limit=MAX_RESULTS):
    """Solution de secours OpenStreetMap (Nominatim) lorsque les miroirs Overpass sont surchargés."""
    import requests

    origin = validate_coordinates(latitude, longitude)
    radius = validate_radius(radius_m)
    lat, lon = origin
    # Conversion approx. rayon en degrés pour le viewbox Nominatim
    dlat = (radius / 1000.0) / 111.32
    dlon = (radius / 1000.0) / max(10.0, 111.32 * math.cos(math.radians(lat)))
    viewbox = f"{lon - dlon:.5f},{lat + dlat:.5f},{lon + dlon:.5f},{lat - dlat:.5f}"

    headers = {
        "User-Agent": os.getenv("APP_USER_AGENT", "AllergyFinderAI/2.0 (INPT Academic Project)"),
        "Accept": "application/json",
    }
    queries = ["restaurant", "cafe"] if include_cafes else ["restaurant"]
    elements = []
    seen = set()
    for term in queries:
        try:
            resp = requests.get(
                os.getenv("NOMINATIM_URL", "https://nominatim.openstreetmap.org/search"),
                params={
                    "q": term,
                    "format": "jsonv2",
                    "limit": min(40, limit * 2),
                    "viewbox": viewbox,
                    "bounded": 1,
                    "extratags": 1,
                    "addressdetails": 1,
                },
                headers=headers,
                timeout=(6, 15),
            )
            if resp.status_code != 200:
                continue
            data = resp.json()
            if not isinstance(data, list):
                continue
            for item in data:
                if not isinstance(item, dict):
                    continue
                osm_type = item.get("osm_type") or "node"
                osm_id = item.get("osm_id")
                if osm_id is None:
                    continue
                key = f"{osm_type}/{osm_id}"
                if key in seen:
                    continue
                extra = item.get("extratags") or {}
                addr = item.get("address") or {}
                raw_name = (item.get("name") or "").strip()
                if not raw_name:
                    continue
                tags = {
                    "name": raw_name,
                    "cuisine": extra.get("cuisine") or "",
                    "website": extra.get("website") or extra.get("contact:website"),
                    "menu": extra.get("menu") or extra.get("menu:url"),
                    "phone": extra.get("phone") or extra.get("contact:phone"),
                    "opening_hours": extra.get("opening_hours"),
                    "amenity": item.get("type") or term,
                    "addr:street": " ".join(
                        str(addr.get(k, "")) for k in ("house_number", "road") if addr.get(k)
                    ).strip(),
                    "addr:city": addr.get("city") or addr.get("town") or addr.get("suburb") or "",
                    "diet:vegetarian": extra.get("diet:vegetarian"),
                    "diet:vegan": extra.get("diet:vegan"),
                }
                elements.append({
                    "type": osm_type if osm_type in ("node", "way", "relation") else "node",
                    "id": osm_id,
                    "lat": item.get("lat"),
                    "lon": item.get("lon"),
                    "tags": tags,
                })
                seen.add(key)
        except (requests.RequestException, ValueError):
            continue

    if not elements:
        return None
    return parse_overpass({"elements": elements}, lat, lon, radius, limit=limit)


def search_nearby(latitude, longitude, radius_m, include_cafes=False, limit=MAX_RESULTS):
    """Interroge Overpass API avec repli automatique sur miroirs publics puis Nominatim."""
    import requests

    query = create_query(latitude, longitude, radius_m, include_cafes=include_cafes)
    headers = {
        "User-Agent": os.getenv("APP_USER_AGENT", "AllergyFinderAI/2.0 (INPT Academic Project)"),
        "Accept": "application/json",
    }

    endpoints = list(dict.fromkeys(OVERPASS_FALLBACKS))
    last_error = None

    for idx, endpoint in enumerate(endpoints):
        try:
            response = requests.post(
                endpoint,
                data={"data": query},
                headers=headers,
                timeout=(6, 20),
            )
        except requests.RequestException as exc:
            last_error = f"Erreur de connexion ({type(exc).__name__}) sur {endpoint}."
            logger.warning("%s", last_error)
            if idx < len(endpoints) - 1:
                time.sleep(0.3)
            continue

        logger.info("Overpass %s -> HTTP %s", endpoint, response.status_code)

        if response.status_code == 429:
            last_error = "Serveur Overpass surchargé (429). Réessayez dans quelques instants."
            continue
        if response.status_code >= 500:
            last_error = f"Serveur Overpass temporairement indisponible (HTTP {response.status_code})."
            continue
        if response.status_code != 200:
            last_error = f"Erreur HTTP {response.status_code} depuis Overpass."
            continue

        try:
            payload = response.json()
        except ValueError:
            last_error = "Overpass a retourné une réponse non JSON."
            logger.warning("Réponse non JSON de %s : %s", endpoint, repr(response.text[:200]))
            continue

        if not isinstance(payload, dict):
            last_error = "Format de réponse Overpass inattendu."
            continue
        if payload.get("remark"):
            raise RestaurantSearchError(payload["remark"])

        return parse_overpass(payload, latitude, longitude, radius_m, limit=limit)

    # Repli automatique vers Nominatim (OpenStreetMap) si tous les miroirs Overpass échouent
    fallback = _search_nominatim_fallback(latitude, longitude, radius_m, include_cafes=include_cafes, limit=limit)
    if fallback:
        logger.info("Repli Nominatim réussi : %d établissement(s).", len(fallback))
        return fallback

    raise RestaurantSearchError(last_error or "Impossible de contacter Overpass API.")


def demo_restaurants(latitude, longitude, radius_m):
    """Cinq établissements fictifs autour de la position choisie ; jamais des lieux réels."""
    lat, lon = validate_coordinates(latitude, longitude)
    radius = validate_radius(radius_m)
    items = json.loads(DATA.read_text(encoding="utf-8"))
    results = []
    for item in items:
        angle = math.radians(item["bearing"])
        d = (radius / 1000.0 * item["fraction"]) / 6371.0088
        p, l = math.radians(lat), math.radians(lon)
        p2 = math.asin(math.sin(p) * math.cos(d) + math.cos(p) * math.sin(d) * math.cos(angle))
        l2 = l + math.atan2(
            math.sin(angle) * math.sin(d) * math.cos(p),
            math.cos(d) - math.sin(p) * math.sin(p2),
        )
        new_lat = math.degrees(p2)
        new_lon = (math.degrees(l2) + 180.0) % 360.0 - 180.0
        results.append(
            _restaurant(
                item["id"],
                item["name"],
                new_lat,
                new_lon,
                (lat, lon),
                cuisine=item["cuisine"],
                address="Lieu fictif — démonstration",
                source="demo",
            )
        )
    return sorted(results, key=lambda r: r["distance_km"])
