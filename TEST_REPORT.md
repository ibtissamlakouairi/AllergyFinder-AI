# Rapport de tests et d’évaluation — AllergyFinder AI (`TEST_REPORT.md`)

**Date d’exécution :** 21 décembre 2026  
**Environnement :** Windows 11 · Python `3.15.2` (venv actif) · Vérification syntaxique Python `3.12.10` (`compileall` code retour `0`)  
**Moteur NLP actif sur ce poste :** mode `regex` compilé (repli automatique : DLL Cython `blis` de `spacy` bloquée par Windows Application Control)  
**OCR local (Tesseract) :** non installé (`ocr_available() == False`)

---

## 1. Résumé exécutif

| Suite / Vérification | Résultat initial (baseline) | Résultat final | Temps |
| --- | --- | --- | --- |
| Tests automatisés (`tests/`) | 33 tests — **1 échec, 13 erreurs** | **60/60 réussis** (1 avertissement PyMuPDF) | 5,23 s |
| Évaluation NLP (`data/evaluation_demo.json`) | Crash (`NameError: _dictionary`) | TP=19, FP=3*, FN=0 — **P=0,8636 / R=1,0000 / F1=0,9268** | 4,53 ms |
| Évaluation NLP étendue FR/EN/AR/fautes (`data/evaluation_extended.json`, hors ambiguïtés) | Non existant | TP=27, FP=0, FN=0 — **P=1,0000 / R=1,0000 / F1=1,0000** | 5,87 ms |
| Compatibilité syntaxique Python 3.12 | Non testée | **`py -3.12 -m compileall` → code 0** | < 1 s |
| Recherche réelle Rabat (live) | Overpass mono-serveur instable | **20 restaurants nommés trouvés** via fallback Nominatim (`0/20` avec lien web/menu OSM) | 21,63 s (incluant timeouts des 3 miroirs Overpass) |
| Navigation navigateur (7 pages Streamlit, `1366×860`) | Non testée | **0 erreur console, 0 exception Streamlit, 0 image cassée** | Complète |
| Audit sécurité (clés API / promesses médicales) | Non réalisé | **0 secret exposé, 0 promesse « 100 % sûr »** | — |

*\*Les 3 « faux positifs » du corpus initial correspondent tous à des mentions **explicitement étiquetées `contexte="ambiguous"`** par prudence (`Farine de lupin` → gluten ambigu, `Lait de coco` → lait ambigu, `peanut butter` → lait ambigu).*

---

## 2. Distinction données simulées vs services réels

| Test / Scénario | Données utilisées | Statut |
| --- | --- | --- |
| Détection des 14 allergènes majeurs (FR/EN) | Textes de test unitaires | Réussi (14/14) |
| Détection arabe (`الجبن`, `السمسم`, `البيض`, `القمح`, `السلمون`, `الروبيان`) | Textes de test unitaires | Réussi |
| Tolérance aux fautes d’orthographe (`mozarella`) | Texte de test unitaire | Réussi |
| Négations et traces avec élision (`Traces possibles d'arachides.`, `Ne contient pas d'amandes ni d'oeufs.`) | Test de régression ajouté après inspection visuelle | Réussi |
| Séparation **déclaré** vs **estimé par l’IA** (`Pâtes pesto`) | Texte de test unitaire | Réussi |
| Classement multicritère & restaurant sans menu | Données fictives + sources structurées/manuelles simulées | Réussi |
| CRUD & déduplication SQLite (`profile`, `searches`, `restaurants`, `menus`, `menu_items`) | Base SQLite temporaire réelle | Réussi |
| Géocodage ville (liste locale + mock Nominatim) | Presets locaux + mock HTTP | Réussi |
| Déduplication spatiale Overpass & repli multi-miroirs | Payload Overpass simulé + mock HTTP 503→200 | Réussi |
| Recherche réelle **Rabat** (rayon 1 500 m, limite 20) | **Service réel** (3 miroirs Overpass + Nominatim) | Réussi (20 restaurants via fallback Nominatim) |
| Extraction HTML (`JSON-LD`, Microdata, `<dl><dt><dd>`, extrait brut) | HTML simulé | Réussi |
| Extraction PDF textuel & PDF vide/scanné | Vrai PDF généré via PyMuPDF | Réussi |
| Extraction image OCR | Test de repli gracieux (Tesseract absent) | Repli propre (`[]`) |
| Sécurité URL (`public_url` SSRF) & `robots.txt` | URLs locales/privées + mock `robots.txt` | Réussi |
| Assistant IA local explicable | Données démo analysées | Réussi |
| Parcours complet Streamlit 7 pages (`AppTest` + navigateur live) | Mode démonstration (hors ligne) | Réussi (0 exception) |

---

## 3. Métriques NLP et limites du corpus

### Corpus initial (`data/evaluation_demo.json`, 14 exemples)
- **True Positives (TP) :** 19
- **False Positives (FP) :** 3 (tous marqués `contexte="ambiguous"` : prudence volontaire sur ingrédients végétaux / farines)
- **False Negatives (FN) :** 0
- **Precision :** `0.8636`
- **Recall :** `1.0000`
- **F1-score :** `0.9268`
- **Temps d’exécution :** `4.53 ms`

### Corpus étendu (`data/evaluation_extended.json`, 16 exemples FR/EN/AR/fautes, hors ambiguïtés)
- **TP :** 27 | **FP :** 0 | **FN :** 0
- **Precision :** `1.0000` | **Recall :** `1.0000` | **F1-score :** `1.0000`
- **Temps d’exécution :** `5.87 ms`

> **Limites scientifiques à rappeler devant le jury :**  
> Ces deux corpus sont de petite taille (14 et 16 exemples) et conçus pour la non-régression technique. Ils **ne mesurent pas** la sécurité médicale réelle, ni la performance sur un large corpus indépendant de menus réels marocains, français ou internationaux.

---

## 4. Résultats détaillés de la recherche réelle à Rabat

- **Point testé :** `34.0209, -6.8416` (Rabat Centre), rayon `1 500 m`, limite `20`.
- **Miroirs Overpass publics :**
  - `overpass.private.coffee` : réponse XML/HTML non JSON (`runtime error` / HTTP 429)
  - `overpass-api.de` : `ReadTimeout` / HTTP 502
  - `overpass.kumi.systems` : réponse XML/HTML non JSON
- **Fallback automatique Nominatim (OpenStreetMap) :** **20 restaurants nommés** retournés (ex. *Grillade Adil*, *The Kitch*, *Le Grand Comptoir*, *Chez Lhaja*, *Cosmopolitan*, *Tacos De Mexico*, *La Mamma*, *Casa Emma*, *Paparotti*).
- **Disponibilité des liens de menu OSM :** `0/20` restaurants disposaient d’un tag `website` ou `menu` renseigné dans OpenStreetMap.
- **Comportement du classement vérifié :** `20/20` restaurants reçoivent `recommendation_score = None` et le statut *Menu non analysé / indisponible* — **aucun** n’est présenté comme compatible par défaut.

---

## 5. Bug réel découvert et corrigé pendant la revue visuelle

Lors de la vérification de la capture `screenshots/05b_details_plats_declares_estimes.png`, le plat *Curry végétal* (`Traces possibles d'arachides.`) était classé en **`mention explicite`** au lieu de **`traces possibles`**.  
- **Cause racine :** dans `ai/allergen_detection.py`, la regex `_TRACE_PATTERN` et `_NEGATION_PATTERN` se terminait par `\b` juste après `d'`, ce qui ne correspond jamais en fin de clause.  
- **Correction :** suppression du `\b` final après l’apostrophe (`(?:de\b|d'|of\b)`) et ajout de deux tests de régression (`Traces possibles d'arachides.` et `Ne contient pas d'amandes ni d'oeufs.`).  
- **Résultat :** tous les tests (`60/60`) réussissent.

---

## 6. Vérification des dépendances

| Package | Version installée (venv) | Contrainte `requirements.txt` | Compatibilité |
| --- | --- | --- | --- |
| `streamlit` | `1.68.0` | `>=1.40,<2` | OK |
| `pandas` | `3.1.2` | `>=2.2,<4` | OK |
| `numpy` | `2.5.5` | `>=1.26,<3` | OK |
| `folium` | `1.0.0` | `>=0.17,<2` | OK |
| `plotly` | `7.2.0` | `>=5.22,<8` | OK |
| `beautifulsoup4` | `4.15.0` | `>=4.12,<5` | OK |
| `PyMuPDF` | `1.28.2` | `>=1.24.10,<2` | OK (1 `DeprecationWarning` interne `typing.ByteString`) |
| `requests` | `2.34.2` | `>=2.32,<3` | OK |
| `Pillow` | `13.0.0` | `>=10.0,<14` | OK |
| `pytest` | `9.2.0` | `>=8.0,<10` | OK |
| `spacy` | `3.8.21` | `>=3.8,<4` | Installé ; DLL `blis` bloquée par Windows Application Control → repli regex automatique opérationnel |
