# AllergyFinder AI

> **DISCOVER MORE. WORRY LESS.**  
> *Projet académique — Master Data & IA, INPT (Rabat)*

Application intelligente en Python / Streamlit destinée aux personnes souffrant d’allergies alimentaires. Elle aide à **localiser des restaurants à proximité**, **collecter leurs menus publics accessibles**, **identifier les allergènes explicitement déclarés et les risques potentiels estimés**, et **classer les établissements selon la transparence et la fiabilité des informations disponibles**.

> **Avertissement éthique et médical :** AllergyFinder AI est un outil d’aide à la lecture documentaire. Il ne garantit **jamais** qu’un plat ou un restaurant est exempt d’allergènes ou « sans danger ». L’absence d’un allergène dans une description ne prouve jamais son absence réelle en cuisine. Confirmez toujours les ingrédients et les contaminations croisées auprès du restaurant.

---

## 1. Problématique et objectifs

Les personnes allergiques rencontrent fréquemment des difficultés lors du choix d’un restaurant : menus absents ou dispersés (HTML, PDF, images), descriptions incomplètes, terminologie multilingue (français, anglais, arabe), ingrédients cachés dans les plats composés et risques de contamination croisée.

**Objectifs du projet :**
- Offrir un **profil allergique personnalisé** (14 allergènes majeurs + allergènes personnalisés).
- Localiser l’utilisateur (GPS ou recherche par ville en secours) et trouver des **restaurants réels via OpenStreetMap**.
- Rechercher et extraire automatiquement les menus publics accessibles (HTML structuré/brut, PDF textuel, saisie manuelle de secours), dans le respect de `robots.txt` et sans jamais inventer de faux menus.
- Détecter les allergènes via NLP multilingue (FR/EN/AR), gérer les **synonymes, fautes d’orthographe, négations, mentions de traces et ambiguïtés végétales**, et distinguer strictement **ingrédients déclarés** et **estimations IA**.
- Classer les établissements de manière **explicable** (complétude, clarté/compatibilité déclarée, fiabilité des sources, fraîcheur, proximité) et synchroniser les résultats avec une **carte interactive Folium**, un **tableau de bord Plotly** et un **assistant IA local**.

---

## 2. Architecture du projet

```text
AllergyFinder_AI/
├── app.py                      # Point d'entrée Streamlit (7 pages + barre latérale synchronisée)
├── LANCER_WINDOWS.bat          # Lanceur automatique Windows (venv + installation + Streamlit)
├── requirements.txt            # Dépendances compatibles Windows / Python 3.12+
├── .env.example                # Modèle de configuration (aucune clé API obligatoire)
├── assets/
│   └── hero_gastronomy.jpg     # Visuel éditorial local (chargé en data URI)
├── components/gps/
│   └── index.html              # Composant local de géolocalisation navigateur
├── ai/
│   ├── preprocessing.py        # Normalisation FR/EN/AR, dédoublonnage, détection d'informativité
│   ├── allergen_detection.py   # NLP lexical (spaCy PhraseMatcher + repli regex), arabe, fuzzy, plats composés
│   ├── recommendation.py       # Classement multicritère explicable (complétude, fiabilité, fraîcheur, distance)
│   ├── assistant.py            # Assistant IA local explicable ancré dans les données de session
│   └── evaluation.py           # Calcul Precision / Recall / F1 sur corpus annotés
├── database/
│   └── db.py                   # Persistance SQLite relationnelle (5 tables, clés étrangères)
├── services/
│   ├── geolocation.py          # Validation GPS, Haversine, recherche de ville (presets + Nominatim)
│   ├── restaurants.py          # Overpass API multi-miroirs + fallback Nominatim + déduplication spatiale
│   ├── http_client.py          # Client HTTP sécurisé (SSRF guard, robots.txt, retries, cache TTL)
│   ├── menu_search.py          # Détection et scoring des liens de menu (FR/EN/AR, priorité PDF officiels)
│   ├── menu_extractor.py       # Extraction JSON-LD, Microdata, <dl>, HTML, PDF (PyMuPDF), OCR optionnel
│   ├── menu_scraper.py         # Orchestration stricte (séparation mode démo / réel, zéro faux menu)
│   └── carte.py                # Carte interactive Folium avec légende et marqueurs par statut
├── ui/
│   ├── theme.py                # Design system centralisé (#103D32, #C5A46D, #F8F5ED, #202A25, SVG)
│   ├── accueil.py              # Page d'accueil éditoriale (Hero, 3 étapes, 4 piliers)
│   ├── profil.py               # Cartes interactives des 14 allergènes + personnalisés + SQLite opt-in
│   ├── recherche.py            # GPS, ville (Rabat…), rayon, filtres, recherche réelle OpenStreetMap
│   ├── resultats.py            # Collecte menus, KPI, carte synchronisée, filtres, classement
│   ├── details.py              # Fiche détaillée (déclaré vs estimé IA, source, date, recommandations)
│   ├── dashboard.py            # 5 KPI réels + 3 graphiques interactifs Plotly
│   └── assistant.py            # Interface conversationnelle de l'assistant IA local
├── data/
│   ├── allergenes.json         # Lexique multilingue FR/EN/AR des 14 allergènes majeurs
│   ├── compound_dishes.json    # Référentiel de plats composés (incluant spécialités marocaines)
│   ├── evaluation_demo.json    # Corpus initial (14 exemples)
│   ├── evaluation_extended.json# Corpus étendu FR/EN/AR/fautes (16 exemples)
│   ├── restaurants_demo.json   # Jeu de test interne (tests automatisés uniquement, absent de l'UI)
│   └── menus_demo.json         # Jeu de test interne (tests automatisés uniquement, absent de l'UI)
├── tests/                      # 60 tests automatisés (unitaires, intégration, SQLite, E2E Streamlit)
├── screenshots/                # Captures d'écran réelles des 7 pages
├── AUDIT_REPORT.md             # Rapport d'audit avant corrections
├── CHANGELOG.md                # Journal détaillé des modifications
├── TEST_REPORT.md              # Résultats réels des tests et métriques NLP
├── DESIGN_SYSTEM.md            # Identité visuelle et composants UI
├── USER_GUIDE.md               # Guide d'utilisation
├── DEMO_GUIDE.md               # Scénario de démonstration devant le jury
└── task.md                     # Suivi de progression du projet
```

---

## 3. Technologies utilisées

- **Python (`98,5 %` du code applicatif hors données/tests)** : logique métier, NLP, API, base de données.
- **Streamlit** : interface multi-pages réactive.
- **HTML / CSS** : personnalisation premium (`Playfair Display`, `Poppins`, palette émeraude/champagne/ivoire) et composant GPS.
- **Folium** : carte interactive OpenStreetMap (sans clé API).
- **Plotly** : visualisations interactives du tableau de bord.
- **BeautifulSoup4 & PyMuPDF** : extraction de menus HTML et PDF textuels.
- **spaCy (`PhraseMatcher`) + repli regex pur Python** : robustesse sous Windows si *Application Control* bloque la DLL `blis`.
- **SQLite** : persistance locale relationnelle (`profile`, `searches`, `restaurants`, `menus`, `menu_items`).
- **Pytest & Streamlit AppTest** : tests automatisés unitaires, d’intégration et E2E.

---

## 4. Installation et lancement sous Windows

### Méthode rapide (1 clic)
Double-cliquez sur **`LANCER_WINDOWS.bat`** (crée `.venv` avec Python 3.12+ si absent, installe les dépendances et lance Streamlit).

### Méthode manuelle (PowerShell)
```powershell
cd C:\Users\user\Desktop\AllergyFinder_AI_Phase1_et_2\AllergyFinder_AI

# 1. Créer et activer l'environnement virtuel (Python 3.12 recommandé)
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Installer les dépendances
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3. Lancer l'application
python -m streamlit run app.py
```

### Configuration des API (`.env.example`)
**Aucune clé API n’est obligatoire.** Les services utilisés par défaut sont publics et gratuits (OpenStreetMap Overpass API, Nominatim). Un fichier `.env.example` documente les variables optionnelles (`OVERPASS_URL`, `NOMINATIM_URL`, limites HTTP, `ENABLE_OCR`, clés LLM optionnelles non activées par défaut pour préserver la confidentialité).

---

## 5. Tests et évaluation

```powershell
# Lancer la suite complète (60 tests)
python -m pytest tests -v

# Évaluer le module NLP (Precision, Recall, F1)
python -m ai.evaluation

# Vérifier la compilation syntaxique Python 3.12
py -3.12 -m compileall -q app.py ai database services ui tests
```

### Résultats obtenus (voir [`TEST_REPORT.md`](TEST_REPORT.md))
- **Tests automatisés :** `60/60 réussis` en `5,23 s`.
- **NLP — corpus initial (`14 exemples`) :** Precision `0,8636` · Recall `1,0000` · F1 `0,9268` *(3 mentions marquées `ambiguous` par prudence : `farine de lupin`, `lait de coco`, `peanut butter`)*.
- **NLP — corpus étendu FR/EN/AR/fautes (`16 exemples`, hors ambiguïtés) :** Precision `1,0000` · Recall `1,0000` · F1 `1,0000`.
- **Test réel Rabat (OpenStreetMap) :** `20` restaurants nommés trouvés via le repli automatique Nominatim (après erreurs/timeouts des 3 miroirs Overpass publics). `0/20` possédaient un site web ou lien de menu dans OSM → `20/20` classés sans score factice.

---

## 6. Captures d’écran

- [Accueil — version épurée (Hero, actions, avertissements)](screenshots/01_accueil_hero.png)
- [Profil allergique — cartes interactives](screenshots/02_profil_allergique.png)
- [Recherche — localisation & raccourcis villes](screenshots/03_recherche_localisation.png)
- [Recherche — résultats réels OpenStreetMap à Rabat](screenshots/03b_recherche_rabat_reel.png)
- [Résultats — carte interactive Folium (20 restaurants réels)](screenshots/04_resultats_carte_folium.png)
- [Résultats — classement explicable](screenshots/04b_resultats_classement.png)
- [Détails du restaurant — mentions explicites, traces et ambiguïtés](screenshots/05_details_restaurant_reel.png)
- [Tableau de bord — KPI & graphiques Plotly](screenshots/06_dashboard_kpi_plotly.png)
- [Tableau de bord — décomposition des scores](screenshots/06b_dashboard_scores_compares.png)
- [Assistant IA — réponse sourcée & rappel de prudence](screenshots/07_assistant_ia_reponse.png)

---

## 7. Limites connues et perspectives

### Limites actuelles
- **Disponibilité des menus réels :** beaucoup de restaurants (notamment au Maroc dans OpenStreetMap, `0/20` à Rabat) ne publient ni URL de site ni lien de menu exploitable. L’application signale honnêtement l’indisponibilité et propose la saisie manuelle.
- **Pages dynamiques JavaScript & PDF scannés / images :** non extraits automatiquement sans navigateur headless ni binaire OCR système (**Tesseract** non installé sur ce poste).
- **Taille des corpus NLP :** les métriques F1 portent sur des corpus synthétiques de non-régression (14 et 16 exemples), non cliniques.
- **Miroirs Overpass publics :** soumis à des limites de charge (HTTP 429 / 502 / timeouts) ; le fallback Nominatim atténue ce risque.
- **Environnement Windows :** lorsque Windows Application Control bloque la DLL `blis` de `spacy`, le système bascule automatiquement vers son moteur regex compilé équivalent.

### Perspectives d’amélioration
- Constitution d’un **corpus annoté de menus réels marocains** (français, arabe standard, darija, anglais).
- Intégration optionnelle de **Tesseract OCR** (`fra+eng+ara`) pour les cartes scannées/images.
- Connecteurs vers des sources officielles enrichies (Google Places API ou bases partenaires restaurateurs avec autorisation explicite).
- Entraînement d’un classifieur contextuel léger (négation/traces/contamination croisée) évalué par validation croisée.
- Cache persistant multi-sessions avec rafraîchissement contrôlé des menus et alertes de fraîcheur.
