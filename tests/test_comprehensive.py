"""Suite complète Pytest : NLP 14 allergènes (FR/EN/AR/fautes/négations/traces/estimations),
classement explicable, base relationnelle SQLite, géocodage, déduplication Overpass,
assistant IA et navigation E2E sur les 7 pages Streamlit.
"""
import tempfile
from pathlib import Path
from unittest.mock import patch
import pytest
from streamlit.testing.v1 import AppTest

from ai.allergen_detection import AllergenDetector
from ai.assistant import answer_question
from ai.evaluation import evaluate
from ai.recommendation import analyze_restaurants, compute_freshness, compute_source_reliability
from database.db import (
    database_stats,
    get_menu_for_restaurant,
    list_searches,
    save_analyzed_menu,
    save_profile,
    save_search,
)
from services.geolocation import geocode_city
from services.menu_extractor import extract_document, extract_html, extract_image_ocr, ocr_available
from services.menu_scraper import demo_menu
from services.http_client import Document
from services.restaurants import demo_restaurants, parse_overpass, search_nearby

APP = str(Path(__file__).resolve().parents[1] / "app.py")


# ---------------------------------------------------------------------------
# 1. NLP : 14 allergènes, multilingue, fautes, négations, traces, estimations
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text,expected_allergen",
    [
        ("Sauce au beurre d'arachide", "Arachides"),
        ("Risotto parmesan et crème", "Lait"),
        ("Salade avec œuf poché et mayonnaise", "Œufs"),
        ("Pain au blé et semoule de couscous", "Blé / céréales contenant du gluten"),
        ("Nouilles au tofu et sauce soja", "Soja"),
        ("Filet de saumon et anchois", "Poissons"),
        ("Poêlée de gambas et langoustines", "Crustacés"),
        ("Tarte aux amandes et pistaches", "Fruits à coque"),
        ("Houmous au tahini et graines de sésame", "Sésame"),
        ("Vinaigrette à la moutarde de Dijon", "Moutarde"),
        ("Velouté de céleri-rave", "Céleri"),
        ("Pain enrichi à la farine de lupin", "Lupin"),
        ("Moules marinières et calamars", "Mollusques"),
        ("Vinaigre contenant des sulfites E220", "Sulfites"),
    ],
)
def test_all_14_major_allergens(text, expected_allergen):
    detector = AllergenDetector({"allergens": [expected_allergen]})
    labels = {f["allergene"] for f in detector.detect(text)}
    assert expected_allergen in labels


def test_arabic_allergen_detection():
    detector = AllergenDetector()
    found = {f["allergene"] for f in detector.detect("سلطة مع الجبن والسمسم والبيض")}
    assert {"Lait", "Sésame", "Œufs"}.issubset(found)


def test_fuzzy_typo_detection():
    detector = AllergenDetector({"allergens": ["Lait"]})
    findings = detector.detect("Pizza mozarella et basilic")
    assert any(f["allergene"] == "Lait" and f.get("match_type") == "fuzzy" for f in findings)


def test_scoped_negation_and_traces():
    detector = AllergenDetector()
    neg = detector.detect("Sans lait ni gluten")
    assert any(f["allergene"] == "Lait" and f["contexte"] == "absence_claim" for f in neg)
    assert any(f["allergene"] == "Blé / céréales contenant du gluten" and f["contexte"] == "absence_claim" for f in neg)

    tr = detector.detect("Peut contenir des traces de lait et d'arachides")
    assert any(f["allergene"] == "Lait" and f["contexte"] == "trace" for f in tr)
    assert any(f["allergene"] == "Arachides" and f["contexte"] == "trace" for f in tr)

    tr_elided = detector.detect("Légumes, lait de coco et riz. Traces possibles d'arachides.")
    assert any(f["allergene"] == "Arachides" and f["contexte"] == "trace" for f in tr_elided)
    assert any(f["allergene"] == "Lait" and f["contexte"] == "ambiguous" for f in tr_elided)

    neg_elided = detector.detect("Ne contient pas d'amandes ni d'oeufs.")
    assert any(f["allergene"] == "Fruits à coque" and f["contexte"] == "absence_claim" for f in neg_elided)
    assert any(f["allergene"] == "Œufs" and f["contexte"] == "absence_claim" for f in neg_elided)


def test_peanut_butter_milk_ambiguous_peanut_mention():
    detector = AllergenDetector()
    findings = detector.detect("Beurre de cacahuète maison")
    assert any(f["allergene"] == "Arachides" and f["contexte"] == "mention" for f in findings)
    assert any(f["allergene"] == "Lait" and f["contexte"] == "ambiguous" for f in findings)


def test_declared_vs_estimated_separation():
    detector = AllergenDetector({"allergens": ["Fruits à coque", "Lait"]})
    result = detector.analyze({"plat": "Pâtes pesto", "description": "Plat du jour servi chaud", "record_type": "dish"})
    assert result["findings"] == []
    assert {f["allergene"] for f in result["estimated_findings"]} == {
        "Blé / céréales contenant du gluten",
        "Lait",
        "Fruits à coque",
    }
    assert result["status"] == "uncertain_claim"


def test_evaluation_extended_corpus():
    import json
    ext_path = Path(__file__).resolve().parents[1] / "data" / "evaluation_extended.json"
    ext = json.loads(ext_path.read_text(encoding="utf-8"))
    report = evaluate(ext, exclude_ambiguous=True)
    assert report["precision"] >= 0.90
    assert report["recall"] >= 0.90
    assert report["f1"] >= 0.90


# ---------------------------------------------------------------------------
# 2. Classement multicritère explicable
# ---------------------------------------------------------------------------

def test_ranking_reliability_freshness_and_unavailable():
    rows = demo_restaurants(34.0209, -6.8416, 1500)
    structured_src = {
        "records": [{"plat": "Salade", "description": "Tomates, concombre, persil, huile d'olive", "source_kind": "html_structured", "record_type": "dish"}],
        "state": "available",
        "urls": ["https://example.com/menu"],
        "kind": "web",
        "retrieved_at": "2026-12-20T20:00:00+00:00",
    }
    old_manual_src = {
        "records": [{"plat": "Extrait 1", "description": "Sauce maison", "source_kind": "manual", "record_type": "excerpt"}],
        "state": "available",
        "urls": [],
        "kind": "manual",
        "retrieved_at": "2025-01-01T00:00:00+00:00",
    }
    assert compute_source_reliability(structured_src, structured_src["records"]) > compute_source_reliability(old_manual_src, old_manual_src["records"])
    assert compute_freshness(structured_src["retrieved_at"]) > compute_freshness(old_manual_src["retrieved_at"])

    analyzed = analyze_restaurants(rows, {rows[0]["id"]: structured_src, rows[1]["id"]: old_manual_src}, {"allergens": ["Lait"]}, 1500)
    assert analyzed[0]["id"] == rows[0]["id"]
    assert all(r["recommendation_score"] is None for r in analyzed if r["analysis_status"] == "not_analyzed")
    assert "complétude" in analyzed[0]["score_components"]["explanation"]


# ---------------------------------------------------------------------------
# 3. Base de données relationnelle SQLite
# ---------------------------------------------------------------------------

def test_relational_db_crud_and_dedup():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "test_rel.sqlite3"
        save_profile(["Lait"], "kiwi", path=path)
        save_search("s-1", 34.02, -6.84, 1500, "demo", 5, label="Rabat", path=path)
        searches = list_searches(path=path)
        assert len(searches) == 1 and searches[0]["label"] == "Rabat"

        rest = demo_restaurants(34.02, -6.84, 1500)[0]
        src = demo_menu(rest)
        save_analyzed_menu(rest, src, src["records"], path=path)
        # Deuxième sauvegarde : doit remplacer proprement sans doubler le menu
        save_analyzed_menu(rest, src, src["records"], path=path)
        fetched = get_menu_for_restaurant(rest["id"], path=path)
        assert fetched is not None
        assert len(fetched["items"]) == len(src["records"])

        stats = database_stats(path=path)
        assert stats["has_profile"] is True
        assert stats["searches"] == 1
        assert stats["restaurants"] == 1
        assert stats["menus"] == 1


# ---------------------------------------------------------------------------
# 4. Géocodage ville & déduplication Overpass
# ---------------------------------------------------------------------------

def test_city_geocode_presets_and_mock():
    lat, lon, label, src = geocode_city("Rabat", allow_network=False)
    assert src == "preset" and 33.9 < lat < 34.1 and -6.95 < lon < -6.75

    with pytest.raises(ValueError):
        geocode_city("", allow_network=False)

    with patch("services.geolocation.requests.get") as mock_get:
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = [{"lat": "33.5731", "lon": "-7.5898", "display_name": "Test City"}]
        lat2, lon2, label2, src2 = geocode_city("VilleInconnueTest", allow_network=True)
        assert src2 == "nominatim" and label2 == "Test City"


def test_overpass_spatial_deduplication_and_fallback():
    payload = {
        "elements": [
            {"type": "node", "id": 1, "lat": 34.0200, "lon": -6.8400, "tags": {"name": "Dar Zaki"}},
            {"type": "way", "id": 2, "center": {"lat": 34.0201, "lon": -6.84005}, "tags": {"name": "Dar Zaki", "website": "https://darzaki.example", "cuisine": "moroccan"}},
        ]
    }
    rows = parse_overpass(payload, 34.02, -6.84, 1500)
    assert len(rows) == 1
    assert rows[0]["website"] == "https://darzaki.example"

    # Vérifie le basculement vers le second miroir en cas d'échec HTTP 503
    class Resp503:
        status_code = 503
        text = "Busy"
    class Resp200:
        status_code = 200
        def json(self):
            return payload

    with patch("requests.post", side_effect=[Resp503(), Resp200()]) as mock_post:
        res = search_nearby(34.02, -6.84, 1500)
        assert mock_post.call_count == 2
        assert len(res) == 1


# ---------------------------------------------------------------------------
# 5. Extraction HTML étendue & OCR gracieux
# ---------------------------------------------------------------------------

def test_html_dl_and_image_ocr_graceful():
    html = """<html><body><main><dl>
      <dt>Tajine poulet</dt><dd>Poulet, citron confit, olives, huile d'olive</dd>
    </dl></main></body></html>"""
    rows = extract_html(html, "https://example.com/menu", assume_menu=True)
    assert len(rows) == 1 and rows[0]["plat"] == "Tajine poulet" and rows[0]["record_type"] == "dish"

    if not ocr_available():
        assert extract_image_ocr(b"\x89PNGfake", "https://example.com/menu.png") == []
        assert extract_document(Document("https://example.com/menu.png", b"\x89PNGfake", "image/png")) == []


# ---------------------------------------------------------------------------
# 6. Assistant IA local explicable
# ---------------------------------------------------------------------------

def test_assistant_grounded_responses():
    empty = answer_question("Quel restaurant recommandes-tu ?", [], {"allergens": ["Lait"]})
    assert "Aucune recherche" in empty

    rows = demo_restaurants(34.02, -6.84, 1500)
    sources = {r["id"]: demo_menu(r) for r in rows}
    analyzed = analyze_restaurants(rows, sources, {"allergens": ["Lait", "Arachides"]}, 1500)

    r_top = answer_question("Quels restaurants sont les mieux documentés ?", analyzed, {"allergens": ["Lait", "Arachides"]})
    assert "Score info" in r_top and "jamais" in r_top.lower()

    r_alert = answer_question("Quels plats contiennent des allergènes à éviter ?", analyzed, {"allergens": ["Lait", "Arachides"]})
    assert "Tajine de poulet" in r_alert or "Pizza mozzarella" in r_alert

    r_one = answer_question("Parle-moi de Restaurant Démo B", analyzed, {"allergens": ["Lait"]})
    assert "Restaurant Démo B" in r_one


# ---------------------------------------------------------------------------
# 7. E2E Streamlit : navigation complète sur les 7 pages
# ---------------------------------------------------------------------------

def test_full_7_pages_e2e():
    import ui.recherche
    import ui.resultats
    from tests.test_app import FAKE_REAL_RESTAURANTS, _mock_collect

    def _assert_no_footer(app_obj):
        all_md = " ".join(m.value or "" for m in app_obj.markdown)
        assert "af-footer" not in all_md
        assert "Prototype académique INPT Master Data" not in all_md

    with (
        patch.object(ui.recherche, "search_nearby", return_value=FAKE_REAL_RESTAURANTS),
        patch.object(ui.recherche, "save_search", return_value=None),
        patch.object(ui.resultats, "collect_menu", side_effect=_mock_collect),
        patch.object(ui.resultats, "_persist_menu", return_value=None),
    ):
        app = AppTest.from_file(APP, default_timeout=25).run()
        assert not app.exception
        _assert_no_footer(app)

        # Profil allergique
        app.sidebar.radio[0].set_value("Profil allergique").run()
        assert not app.exception
        _assert_no_footer(app)
        app.multiselect[0].set_value(["Lait", "Arachides"])
        next(b for b in app.button if b.label == "Valider le profil").click().run()
        assert not app.exception

        # Recherche (mode réel uniquement)
        app.sidebar.radio[0].set_value("Recherche").run()
        assert not app.exception
        _assert_no_footer(app)
        assert not any("Démonstration" in str(r.options) for r in app.radio)
        next(b for b in app.button if b.label == "Lancer la recherche").click().run()
        assert not app.exception
        assert app.session_state["search"]["mode"] == "real"

        # Résultats
        next(b for b in app.button if b.label == "Voir les résultats").click().run()
        assert not app.exception
        _assert_no_footer(app)
        assert not any("Analyser les menus fictifs" in b.label for b in app.button)
        next(b for b in app.button if b.label == "Rechercher et analyser les menus").click().run()
        assert not app.exception
        assert app.metric[2].value == "1"

        # Détails du restaurant
        next(b for b in app.button if b.label == "Consulter le menu analysé").click().run()
        assert not app.exception
        _assert_no_footer(app)
        assert app.session_state["nav"] == "Détails du restaurant"

        # Tableau de bord
        app.sidebar.radio[0].set_value("Tableau de bord").run()
        assert not app.exception
        _assert_no_footer(app)
        assert app.metric[0].value == "2"

        # Assistant IA
        app.sidebar.radio[0].set_value("Assistant IA").run()
        assert not app.exception
        _assert_no_footer(app)
        app.button[0].click().run()
        assert not app.exception
        assert len(app.session_state["assistant_history"]) == 2
