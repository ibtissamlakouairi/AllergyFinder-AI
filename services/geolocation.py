"""Validation des coordonnées, distance Haversine, recherche de ville (secours) et widget GPS."""
import math
import os
from pathlib import Path
import requests

RABAT_EXEMPLE = (34.0209, -6.8416)
NOMINATIM_URL = os.getenv("NOMINATIM_URL", "https://nominatim.openstreetmap.org/search")
USER_AGENT = os.getenv("APP_USER_AGENT", "AllergyFinderAI/2.0 (INPT Master Data and AI academic project)")

# Répertoire local instantané utilisé en secours hors ligne ou lorsque Nominatim est inaccessible.
CITY_PRESETS = {
    "Rabat": (34.0209, -6.8416),
    "Rabat — Agdal": (33.9981, -6.8498),
    "Rabat — Hassan / Centre": (34.0181, -6.8325),
    "Rabat — Hay Riad": (33.9588, -6.8712),
    "Salé": (34.0531, -6.7985),
    "Casablanca": (33.5731, -7.5898),
    "Marrakech": (31.6295, -7.9811),
    "Fès": (34.0181, -5.0078),
    "Tanger": (35.7595, -5.8340),
    "Agadir": (30.4278, -9.5981),
    "Meknès": (33.8935, -5.5473),
    "Oujda": (34.6814, -1.9086),
    "Tétouan": (35.5785, -5.3684),
    "Kénitra": (34.2610, -6.5802),
    "Essaouira": (31.5085, -9.7595),
    "Paris": (48.8566, 2.3522),
    "Lyon": (45.7640, 4.8357),
    "Marseille": (43.2965, 5.3698),
    "Bruxelles": (50.8503, 4.3517),
    "Montréal": (45.5017, -73.5673),
    "Madrid": (40.4168, -3.7038),
    "Londres": (51.5072, -0.1276),
}


def validate_coordinates(latitude, longitude):
    lat, lon = float(latitude), float(longitude)
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise ValueError("Coordonnées non valides.")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Latitude entre -90 et 90, longitude entre -180 et 180.")
    return lat, lon


def distance_km(lat1, lon1, lat2, lon2):
    """Distance à vol d'oiseau calculée par la formule de Haversine."""
    lat1, lon1 = validate_coordinates(lat1, lon1)
    lat2, lon2 = validate_coordinates(lat2, lon2)
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0088 * 2 * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def geocode_city(query, allow_network=True):
    """Résout un nom de ville en coordonnées (lat, lon, display_name, source).

    Consulte d'abord le répertoire local (instantané, hors ligne), puis Nominatim (OpenStreetMap).
    """
    cleaned = str(query or "").strip()
    if not cleaned:
        raise ValueError("Veuillez saisir un nom de ville.")

    # 1. Correspondance exacte ou partielle locale (instantanée)
    lower = cleaned.casefold()
    for city, coords in CITY_PRESETS.items():
        if city.casefold() == lower:
            return coords[0], coords[1], city, "preset"
    for city, coords in CITY_PRESETS.items():
        if lower in city.casefold() and len(lower) >= 3:
            return coords[0], coords[1], city, "preset"

    if not allow_network:
        raise ValueError(f"Ville « {cleaned} » introuvable dans la liste locale.")

    # 2. Géocodage en ligne Nominatim (aucune clé requise, respecte User-Agent)
    try:
        response = requests.get(
            NOMINATIM_URL,
            params={"q": cleaned, "format": "json", "limit": 1, "accept-language": "fr"},
            headers={"User-Agent": USER_AGENT},
            timeout=(5, 10),
        )
        if response.status_code != 200:
            raise ValueError(f"Service de géocodage indisponible (HTTP {response.status_code}).")
        data = response.json()
        if not data:
            raise ValueError(f"Ville « {cleaned} » introuvable. Essayez une ville principale (ex. Rabat).")
        lat, lon = validate_coordinates(data[0]["lat"], data[0]["lon"])
        label = str(data[0].get("display_name") or cleaned)[:120]
        return lat, lon, label, "nominatim"
    except requests.RequestException as exc:
        raise ValueError(
            f"Impossible de joindre le service de géocodage ({type(exc).__name__}). "
            "Sélectionnez une ville prédéfinie ou saisissez les coordonnées manuellement."
        ) from exc


def gps_widget():
    """Composant navigateur local ; appelé uniquement sur la page Recherche."""
    import streamlit.components.v1 as components

    component = components.declare_component(
        "allergyfinder_gps",
        path=str(Path(__file__).resolve().parents[1] / "components" / "gps"),
    )
    return component(key="allergyfinder_gps", default=None)
