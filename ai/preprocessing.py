"""Nettoyage et normalisation multilingue (FR/EN/AR) pour l'analyse NLP ; conserve le texte d'origine."""
import html
import re
import unicodedata
import pandas as pd

_ARABIC_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_ARABIC_ALEF = re.compile(r"[أإآٱ]")


def normalize(text):
    """Normalise accents, ligatures, ponctuation typographique et diacritiques arabes."""
    raw = html.unescape(str(text or ""))
    value = raw.casefold().replace("œ", "oe").replace("æ", "ae")
    value = (
        value.replace("’", "'")
        .replace("‘", "'")
        .replace("`", "'")
        .replace("‐", "-")
        .replace("‑", "-")
        .replace("–", "-")
        .replace("—", "-")
    )
    # Normalisation arabe légère (diacritiques, tatweel, alef, alif maqsura)
    value = _ARABIC_DIACRITICS.sub("", value)
    value = _ARABIC_ALEF.sub("ا", value).replace("ى", "ي")
    # Décomposition Unicode uniquement pour les lettres latines (préserve les caractères arabes)
    out = []
    for char in unicodedata.normalize("NFKD", value):
        if unicodedata.combining(char):
            continue
        out.append(char)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def clean_display_text(text):
    """Nettoie un texte pour l'affichage tout en préservant les accents et la casse."""
    value = html.unescape(str(text or ""))
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def clean_records(records):
    """Supprime les doublons exacts sans perdre les URL et les numéros de page."""
    if not records:
        return []
    frame = pd.DataFrame(records)
    for column in ("plat", "description", "source_kind", "record_type"):
        if column not in frame:
            frame[column] = ""
        frame[column] = frame[column].fillna("").astype(str).map(clean_display_text)
    for column in ("source_url", "page"):
        if column not in frame:
            frame[column] = None
    frame["text_normalized"] = [
        normalize(f"{name} ; {description}")
        for name, description in zip(frame["plat"], frame["description"])
    ]
    frame = frame[frame["text_normalized"] != ";"].drop_duplicates(
        subset=["text_normalized", "source_kind", "source_url", "page"]
    )
    return frame.astype(object).where(pd.notna(frame), None).to_dict(orient="records")


def informative_description(text):
    """Vérifie qu'une description est suffisamment détaillée pour une lecture informative."""
    value = normalize(text)
    if not value or len(value) < 12:
        return False
    unknown = (
        "composition inconnue",
        "composition non precisee",
        "ingredients inconnus",
        "ingredient inconnu",
        "non renseigne",
        "not specified",
        "unknown ingredients",
        "sauce maison",
        "recette secrete",
        "a la facon du chef",
        "selon arrivage",
    )
    return not any(term in value for term in unknown) and len(value.split()) >= 3
