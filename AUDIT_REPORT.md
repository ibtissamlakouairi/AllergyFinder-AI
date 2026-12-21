# Rapport d’audit technique — AllergyFinder AI (`AUDIT_REPORT.md`)

**Date :** 20 décembre 2026  
**Périmètre analysé :** 35 fichiers initiaux (code Python, HTML/CSS, données JSON, configuration Streamlit, dépendances, tests existants et README).  
**Sauvegarde originale effectuée :** oui (`AllergyFinder_AI_Backup_Original` hors dossier modifié + archive originale `AllergyFinder_AI.zip` conservée intacte).

---

## 1. Synthèse de l’état initial (avant corrections)

Lors de l’exécution de la suite de tests initiale (`unittest discover -s tests -v`) :

- **Résultat baseline :** `Ran 33 tests in 1.484s — FAILED (failures=1, errors=13)`
- **`python -m ai.evaluation` :** plantage immédiat (`NameError: name '_dictionary' is not defined`)
- **Application Streamlit (`app.py`) :** exception bloquante dès la navigation vers **Résultats** (`NameError: name '_dictionary' is not defined`)

---

## 2. Problèmes identifiés par module

### A. Intelligence artificielle & NLP (`ai/allergen_detection.py`) — CRITIQUE
1. `import spacy` et `PhraseMatcher` absents du fichier.
2. Fonction `_dictionary()` appelée dans `__init__` mais **jamais définie**.
3. Méthode `detect()` **définie deux fois** : la première implémentation regex était silencieusement écrasée par une seconde implémentation spaCy cassée référençant `self.nlp` et `self.matcher` non initialisés.
4. **Blocage OS Windows découvert lors des tests réels :** la DLL Cython `blis` de `spacy` est bloquée par la politique *Application Control* sur le poste Windows (`ImportError: DLL load failed while importing cy`). Sans solution de repli, toute l’application plante sur ce poste.
5. Aucune tolérance aux fautes d’orthographe (`mozarella`).
6. Aucune prise en charge de l’arabe (`حليب`, `سمسم`, `قمح`, `بيض`, etc.).
7. Négations et traces composées non détectées au-delà du mot immédiat (`sans lait ni gluten`, `traces de lait et d'arachides`).
8. Aucune distinction entre **ingrédients explicitement déclarés** et **ingrédients potentiels estimés par l’IA** (plats composés tels que `pesto`, `pastilla`, `amlou`, `carbonara`, `houmous`).

### B. Dépendances & environnement
1. `requirements.txt` épinglait `pandas>=2.2,<3`, incompatible avec la version installée (`pandas 3.1.2`).
2. `pytest` et `plotly` absents de l’environnement virtuel et de `requirements.txt`.
3. Fichier `.env.example` absent.
4. `README.md` et `README_PHASE2.md` étaient des doublons exacts (9 397 octets chacun).

### C. Géolocalisation & recherche de restaurants (`services/geolocation.py`, `services/restaurants.py`)
1. Absence de **recherche par ville** en solution de secours en cas de refus/échec GPS.
2. Un seul serveur Overpass (`overpass.private.coffee`) sans miroir de secours, sans retry ni fallback.
3. **Constat réel en test live (Rabat) :** les 3 miroirs Overpass publics testés (`private.coffee`, `kumi.systems`, `overpass-api.de`) retournaient simultanément des erreurs HTTP 429, 502 ou pages HTML/XML `runtime error`.
4. Déduplication uniquement par clé OSM `type/id` (un même restaurant encodé en `node` + `way` apparaissait deux fois).
5. `print()` de débogage laissés dans le code de production au lieu de `logging`.

### D. Récupération & extraction de menus (`services/http_client.py`, `services/menu_search.py`, `services/menu_extractor.py`, `services/menu_scraper.py`)
1. Pas de retry sur erreurs transitoires HTTP 502/503/504 ni de cache TTL en mémoire.
2. Pas de détection de liens arabes (`منيو`, `القائمة`) ni de priorisation du domaine officiel face aux réseaux sociaux.
3. Extraction HTML limitée à JSON-LD et 3 sélecteurs CSS (absence de `.menu-item` et `<dl><dt><dd>`).
4. Pas de gestion explicite des menus au format image ni de détection propre de disponibilité OCR (`Tesseract` absent du poste).
5. **Constat réel Rabat (20 restaurants via Nominatim) :** `0/20` restaurants disposaient d’un tag `website` ou `menu` renseigné dans OpenStreetMap, confirmant la nécessité d’un statut honnête *Menu indisponible* et d’un ajout manuel d’URL/texte.

### E. Classement (`ai/recommendation.py`)
1. Le score ignorait totalement la **fiabilité des sources** et la **fraîcheur des données**.
2. La formule récompensait la présence de mentions du profil sans distinguer clarté/compatibilité déclarée et complétude.

### F. Base de données (`database/db.py`)
1. Table unique `profile` (id=1). Aucune persistance relationnelle pour les recherches, restaurants, menus et plats analysés.

### G. Carte interactive (`services/carte.py`)
1. Absence de code couleur par statut textuel et de légende visuelle.
2. **Alerte détectée pendant les tests :** les tuiles `CartoDB positron` exigent désormais une clé API (avertissement Folium `UserWarning`). Repli propre vers `OpenStreetMap` gratuit.

### H. Interfaces & Design (`app.py`, `ui/*`)
1. Apparence Streamlit standard sans identité de marque (palette par défaut `#176D56 / #F7F9F7`).
2. Pages manquantes : **Détails du restaurant**, **Tableau de bord Plotly**, **Assistant IA**.
3. Absence de cartes interactives pour les 14 allergènes majeurs sur la page Profil.
4. Absence de filtres par cuisine / disponibilité synchronisés avec la carte.
5. `tests/test_services.py` : mocks `requests.post` sans `status_code = 200`, provoquant 2 erreurs artificielles.
