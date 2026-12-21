"""Classement multicritère explicable de pertinence documentaire et de compatibilité indicative.

IMPORTANT : Le score ne représente JAMAIS une probabilité de sécurité médicale.
Un restaurant dont le menu est indisponible n'est JAMAIS classé comme compatible par défaut.
"""
from datetime import datetime, timezone
import numpy as np
from ai.preprocessing import clean_records
from ai.allergen_detection import AllergenDetector

SCORE_DESCRIPTION = (
    "30 % complétude des descriptions + 25 % clarté / compatibilité déclarée + "
    "20 % fiabilité de la source + 10 % fraîcheur des données + 15 % proximité."
)

# Indice de fiabilité selon la nature de la source (jamais une certification médicale)
SOURCE_RELIABILITY = {
    "html_structured": 0.90,
    "pdf_excerpt": 0.65,
    "html_excerpt": 0.55,
    "manual": 0.45,
    "demo": 0.60,
}


def compute_source_reliability(source, rows):
    """Calcule un indice de fiabilité [0, 1] à partir de la nature des données extraites."""
    if not source or not rows:
        return 0.0
    kinds = [r.get("source_kind", "") for r in rows]
    scores = [SOURCE_RELIABILITY.get(k, 0.40) for k in kinds]
    base = float(np.mean(scores)) if scores else 0.0
    # Bonus léger si un lien public direct est rattaché et que les entrées sont des plats structurés
    has_url = bool(source.get("urls"))
    dish_ratio = float(np.mean([r.get("record_type") == "dish" for r in rows]))
    if has_url and dish_ratio >= 0.5:
        base = min(1.0, base + 0.05)
    return round(base, 3)


def compute_freshness(retrieved_at):
    """Calcule un indice de fraîcheur [0, 1] basé sur l'âge de la collecte."""
    if not retrieved_at:
        return 0.5
    try:
        ts = datetime.fromisoformat(str(retrieved_at).replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        age_days = max(0.0, (datetime.now(timezone.utc) - ts).total_seconds() / 86400.0)
        # Décroissance douce : ~1.0 le jour même, ~0.85 à 7j, ~0.55 à 30j, plancher 0.20
        return round(float(max(0.20, np.exp(-age_days / 45.0))), 3)
    except (ValueError, TypeError):
        return 0.5


def reliability_label(value):
    if value >= 0.80:
        return "Élevée (structurée)"
    if value >= 0.55:
        return "Moyenne (textuelle)"
    if value > 0:
        return "Limitée (partielle)"
    return "Non disponible"


def score_information(rows, distance_km, radius_m, has_profile, source=None):
    """Calcule le score documentaire explicable sur 100 et le détail de ses composantes."""
    if not rows:
        return None, {
            "coverage": 0.0,
            "relevance": 0.0,
            "compatibility": 0.0,
            "reliability": 0.0,
            "freshness": 0.0,
            "proximity": 0.0,
            "missing_ratio": 1.0,
            "explanation": "Menu indisponible : aucun classement de compatibilité attribué.",
        }

    coverage = float(np.mean([bool(r["informative"]) for r in rows]))
    missing_ratio = float(1.0 - coverage)
    relevance = float(np.mean([bool(r["profile_findings"]) for r in rows]))
    reliability = compute_source_reliability(source, rows)
    freshness = compute_freshness(source.get("retrieved_at") if source else None)
    proximity = float(np.clip(1.0 - distance_km / max(radius_m / 1000.0, 0.001), 0.0, 1.0))

    if has_profile:
        # Proportion de plats sans mention ni estimation conflictuelle (à confirmer — jamais "sans danger"!)
        clean_ratio = float(np.mean([r["status"] == "not_mentioned" for r in rows]))
        uncertain_ratio = float(np.mean([r["status"] == "uncertain_claim" for r in rows]))
        compatibility = float(np.clip(clean_ratio + 0.35 * uncertain_ratio, 0.0, 1.0))
        score = (
            0.30 * coverage
            + 0.25 * compatibility
            + 0.20 * reliability
            + 0.10 * freshness
            + 0.15 * proximity
        )
    else:
        compatibility = 0.0
        score = 0.45 * coverage + 0.25 * reliability + 0.10 * freshness + 0.20 * proximity

    explanation = (
        f"Score explicable : complétude {coverage:.0%}, "
        + (f"absence de mention profil {compatibility:.0%}, " if has_profile else "")
        + f"fiabilité {reliability:.0%}, fraîcheur {freshness:.0%}, proximité {proximity:.0%}."
    )
    if missing_ratio > 0.4:
        explanation += f" Attention : {missing_ratio:.0%} des entrées sont insuffisamment décrites."

    return round(100.0 * score, 1), {
        "coverage": round(coverage, 3),
        "relevance": round(relevance, 3),
        "compatibility": round(compatibility, 3),
        "reliability": round(reliability, 3),
        "freshness": round(freshness, 3),
        "proximity": round(proximity, 3),
        "missing_ratio": round(missing_ratio, 3),
        "explanation": explanation,
    }


def analyze_restaurants(restaurants, menu_sources, profile, radius_m):
    """Analyse l'ensemble des restaurants trouvés et les classe par score explicable."""
    detector = AllergenDetector(profile)
    output = []
    for restaurant in restaurants:
        r = dict(restaurant)
        source = (menu_sources or {}).get(r["id"])
        records = clean_records(source.get("records", [])) if source else []
        rows = [detector.analyze(row) for row in records]
        score, factors = score_information(
            rows, r["distance_km"], radius_m, bool(detector.selected), source=source
        )
        if not source:
            state = "not_analyzed"
        elif not rows:
            state = "unavailable"
        else:
            state = "analyzed"

        counts = {
            key: sum(row["status"] == key for row in rows)
            for key in ("mention_detected", "uncertain_claim", "insufficient", "not_mentioned", "no_profile")
        }
        detected_allergens = sorted({
            f["allergene"]
            for row in rows
            for f in row["profile_findings"]
            if f["contexte"] in ("mention", "trace")
        })
        estimated_allergens = sorted({
            f["allergene"]
            for row in rows
            for f in row.get("estimated_profile_findings", [])
        })
        all_allergens = sorted({
            f["allergene"]
            for row in rows
            for f in row["findings"]
            if f["contexte"] in ("mention", "trace")
        })

        r.update(
            menu=rows,
            analysis_status=state,
            recommendation_score=score,
            score_components=factors,
            counts=counts,
            detected_allergens=detected_allergens,
            estimated_allergens=estimated_allergens,
            all_detected_allergens=all_allergens,
            reliability_label=reliability_label(factors["reliability"]),
            menu_source=source,
        )
        output.append(r)

    # Les restaurants sans menu analysé restent visibles, toujours classés après les documentés.
    return sorted(
        output,
        key=lambda r: (
            r["recommendation_score"] is None,
            -(r["recommendation_score"] or 0.0),
            r["distance_km"],
            r["name"],
        ),
    )
