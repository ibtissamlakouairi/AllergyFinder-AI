"""Test d'intégration Streamlit en mode réel (appels réseau simulés via mocks)."""
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
import ui.recherche
import ui.resultats

APP = str(Path(__file__).resolve().parents[1] / "app.py")

FAKE_REAL_RESTAURANTS = [
    {
        "id": "node/101",
        "name": "Restaurant Atlas",
        "latitude": 34.0220,
        "longitude": -6.8420,
        "distance_km": 0.13,
        "cuisine": "marocaine",
        "website": "https://atlas-rabat.example",
        "menu_url": "https://atlas-rabat.example/menu",
        "address": "Avenue Mohammed V, Rabat",
        "phone": None,
        "opening_hours": None,
        "amenity": "restaurant",
        "diet_vegetarian": None,
        "diet_vegan": None,
        "source": "openstreetmap",
        "menu": [],
        "analysis_status": "not_analyzed",
        "recommendation_score": None,
    },
    {
        "id": "node/102",
        "name": "Bistro Hassan",
        "latitude": 34.0190,
        "longitude": -6.8390,
        "distance_km": 0.32,
        "cuisine": "française",
        "website": None,
        "menu_url": None,
        "address": "Quartier Hassan, Rabat",
        "phone": None,
        "opening_hours": None,
        "amenity": "restaurant",
        "diet_vegetarian": None,
        "diet_vegan": None,
        "source": "openstreetmap",
        "menu": [],
        "analysis_status": "not_analyzed",
        "recommendation_score": None,
    },
]


def _mock_collect(restaurant, override_url=None, client=None):
    if restaurant["id"] == "node/101":
        return {
            "records": [
                {
                    "plat": "Tajine de poulet",
                    "description": "Poulet, citron confit, olives, beurre.",
                    "source_url": "https://atlas-rabat.example/menu",
                    "source_kind": "html_structured",
                    "record_type": "dish",
                    "page": None,
                },
                {
                    "plat": "Salade marocaine",
                    "description": "Tomates, concombre, oignons et huile d'olive.",
                    "source_url": "https://atlas-rabat.example/menu",
                    "source_kind": "html_structured",
                    "record_type": "dish",
                    "page": None,
                },
            ],
            "state": "available",
            "note": "Menu structuré trouvé via un lien direct ; contenu non vérifié.",
            "urls": ["https://atlas-rabat.example/menu"],
            "kind": "web",
            "error_reason": None,
            "retrieved_at": "2026-12-21T01:00:00+00:00",
        }
    return {
        "records": [],
        "state": "unavailable",
        "note": "Aucun site web ni lien de menu fourni par OpenStreetMap.",
        "urls": [],
        "kind": "web",
        "error_reason": "no_website",
        "retrieved_at": "2026-12-21T01:00:00+00:00",
    }


class AppIntegrationTests(unittest.TestCase):
    def test_real_workflow_no_footer_no_demo_mode(self):
        with (
            patch.object(ui.recherche, "search_nearby", return_value=FAKE_REAL_RESTAURANTS),
            patch.object(ui.recherche, "save_search", return_value=None),
            patch.object(ui.resultats, "collect_menu", side_effect=_mock_collect),
            patch.object(ui.resultats, "_persist_menu", return_value=None),
        ):
            app = AppTest.from_file(APP, default_timeout=20).run()
            self.assertFalse(app.exception)
            self.assertFalse(any("Prototype académique INPT" in (m.value or "") for m in app.markdown))
            self.assertFalse(any("af-footer" in (m.value or "") for m in app.markdown))

            app.sidebar.radio[0].set_value("Profil allergique").run()
            self.assertFalse(app.exception)
            app.multiselect[0].set_value(["Lait", "Arachides"])
            app.text_input[0].set_value("Kiwi")
            next(b for b in app.button if b.label == "Valider le profil").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["profile"]["allergens"], ["Lait", "Arachides"])

            app.sidebar.radio[0].set_value("Recherche").run()
            self.assertFalse(app.exception)
            # Le mode démonstration fictive ne doit plus apparaître dans l'interface
            self.assertFalse(any("Démonstration" in (r.label or "") or "Démonstration" in str(r.options) for r in app.radio))
            next(b for b in app.button if b.label == "Lancer la recherche").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["search"]["mode"], "real")
            self.assertEqual(len(app.session_state["search"]["restaurants"]), 2)

            next(b for b in app.button if b.label == "Voir les résultats").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["nav"], "Résultats")
            self.assertEqual(app.metric[0].value, "2")
            self.assertFalse(any("Analyser les menus fictifs" in b.label for b in app.button))

            next(b for b in app.button if b.label == "Rechercher et analyser les menus").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[2].value, "1")
            self.assertEqual(len(app.session_state["search"]["menu_sources"]), 2)
            self.assertTrue(all(v["kind"] == "web" for v in app.session_state["search"]["menu_sources"].values()))
            self.assertTrue(any("Score info" == m.label for m in app.metric))


if __name__ == "__main__":
    unittest.main()
