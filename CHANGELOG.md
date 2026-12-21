# Journal des modifications — AllergyFinder AI (`CHANGELOG.md`)

## [2.1.0] — 2026-12-21 — Suppression du pied de page & mode réel uniquement dans l'UI

### Supprimé
- **`ui/theme.py` et les 7 pages (`ui/accueil.py`, `ui/profil.py`, `ui/recherche.py`, `ui/resultats.py`, `ui/details.py`, `ui/dashboard.py`, `ui/assistant.py`) :** suppression complète du pied de page (`.af-footer` et fonction `footer()`) contenant *« AllergyFinder AI · DISCOVER MORE. WORRY LESS. »* et *« Données cartographiques © OpenStreetMap contributors · Prototype académique INPT Master Data & AI »*. Le logo de la barre latérale et l'attribution OpenStreetMap sur la carte Folium sont conservés.
- **`ui/recherche.py`, `ui/resultats.py`, `ui/details.py`, `ui/dashboard.py` :** suppression du sélecteur et des libellés liés au mode *« Démonstration (fictive) »* ainsi que des badges `FICTIF`. L'interface recherche désormais uniquement des restaurants réels via OpenStreetMap (Overpass API + repli Nominatim). Les jeux `data/restaurants_demo.json` et `data/menus_demo.json` restent conservés uniquement pour les tests automatisés et l'évaluation NLP.

### Amélioré
- **`ui/theme.py`, `ui/accueil.py`, `ui/recherche.py` :** correction du retour à la ligne des boutons de navigation supérieure (`Profil`, `Recherche`, `Résultats`, `Dashboard`) et réorganisation des raccourcis de villes sur 2 lignes (`Rabat`, `Agdal`, `Paris` / `Casablanca`, `Marrakech`) pour éviter toute coupure au milieu d'un mot.
- **`tests/test_app.py` et `tests/test_comprehensive.py` :** adaptation des tests E2E Streamlit au mode réel uniquement (mocks réseau) et assertions vérifiant l'absence du pied de page et du mode démonstration (`60/60` réussis).
- **`screenshots/` :** actualisation des 11 captures d'écran avec la recherche réelle à Rabat (`20` restaurants OpenStreetMap).

---

## [2.0.0] — 2026-12-20 — Audit, Corrections, Optimisation & Refonte Premium

### Corrigé
- **`ai/allergen_detection.py` :** restauration de `_dictionary()`, suppression de la méthode `detect()` dupliquée, support `spacy.blank("fr") + PhraseMatcher` avec repli automatique **regex compilé pur Python** lorsque Windows Application Control bloque la DLL `blis`.
- **`ai/allergen_detection.py` :** correction du faux positif `"farine de lupin"` → gluten (traitement contextuel `ambiguous` pour les farines non-blé et laits/beurres végétaux).
- **`tests/test_services.py` :** correction des mocks HTTP (`status_code = 200`).
- **`services/carte.py` :** remplacement des tuiles `CartoDB positron` (avertissement clé API) par `OpenStreetMap` libre et sans clé.
- **`ui/profil.py` :** échappement HTML (`html.escape`) des allergènes personnalisés saisis par l’utilisateur (prévention XSS).

### Ajouté
- **`data/compound_dishes.json` :** référentiel de plats et préparations composés (incluant spécialités marocaines : pastilla, amlou, chebakia, sellou, msemen, harira, baghrir) pour l’estimation IA séparée des déclarations explicites.
- **`data/evaluation_extended.json` :** corpus étendu de 16 cas (FR, EN, arabe, fautes de frappe, négations composées, traces).
- **`ai/assistant.py` :** assistant IA local explicable et ancré exclusivement dans les données de session.
- **`ui/theme.py` :** système de design centralisé (vert émeraude `#103D32`, champagne `#C5A46D`, ivoire `#F8F5ED`, noir doux `#202A25`, Playfair Display + Poppins, logo vectoriel SVG bouclier/feuille/IA, badges accessibles, responsive mobile/tablette).
- **`ui/details.py` :** nouvelle page **Détails du restaurant** séparant ingrédients explicitement déclarés et estimations IA.
- **`ui/dashboard.py` :** nouvelle page **Tableau de bord** avec 5 KPI réels et 3 graphiques interactifs Plotly.
- **`ui/assistant.py` :** nouvelle page **Assistant IA** conversationnelle avec suggestions rapides.
- **`assets/hero_gastronomy.jpg` :** photographie gastronomique haute définition générée localement (aucune dépendance réseau, aucun problème de droits d’auteur).
- **`.env.example` :** modèle de configuration documenté (sans aucune clé codée en dur).
- **`tests/test_comprehensive.py` :** 27 nouveaux tests couvrant les 14 allergènes majeurs, arabe, fuzzy, négations/traces, classement multicritère, SQLite relationnel, géocodage ville, déduplication Overpass, OCR gracieux, Assistant IA et navigation E2E sur les 7 pages.
- **Documentation :** `AUDIT_REPORT.md`, `CHANGELOG.md`, `TEST_REPORT.md`, `DESIGN_SYSTEM.md`, `USER_GUIDE.md`, `DEMO_GUIDE.md`.

### Amélioré
- **`data/allergenes.json` :** lexique enrichi FR / EN / AR pour les 14 allergènes majeurs.
- **`ai/preprocessing.py` :** normalisation Unicode complète incluant diacritiques arabes et entités HTML.
- **`ai/recommendation.py` :** score multicritère explicable intégrant complétude (30 %), clarté/compatibilité déclarée (25 %), fiabilité de la source (20 %), fraîcheur (10 %) et proximité (15 %).
- **`database/db.py` :** schéma relationnel complet (`profile`, `searches`, `restaurants`, `menus`, `menu_items`) avec clés étrangères (`PRAGMA foreign_keys = ON`) et déduplication, 100 % rétrocompatible avec `profile`.
- **`services/geolocation.py` :** recherche par ville (`CITY_PRESETS` hors ligne + Nominatim en ligne).
- **`services/restaurants.py` :** multi-miroirs Overpass, fallback automatique Nominatim (testé en direct sur Rabat : 20 restaurants en 0,71 s), filtrage des entrées sans nom, déduplication spatiale (< 35 m), logging propre.
- **`services/http_client.py`, `services/menu_search.py`, `services/menu_extractor.py`, `services/menu_scraper.py` :** retries 502/503/504, cache TTL en mémoire, détection de liens arabes, support `<dl><dt><dd>` et `.menu-item`, détection propre d’OCR indisponible.
- **`services/carte.py` :** marqueurs colorés par statut textuel, popups échappées et stylisées, légende intégrée.
- **`components/gps/index.html` :** styling harmonisé vert émeraude / champagne et affichage de la précision GPS.
- **`requirements.txt` :** compatibilité `pandas>=2.2,<4`, ajout de `plotly`, `pytest`, `Pillow`.
