# AllergyFinder AI — Phase 2
Prototype académique local : récupération de menus, NLP lexical et classement documentaire. Ce n'est pas un outil de validation médicale.

## Mise à jour de votre projet Phase 1 (recommandée)
1. Sauvegarder votre dossier AllergyFinder_AI actuel. Fermer Streamlit (Ctrl+C).
2. Extraire l'archive de mise à jour. Elle contient des chemins relatifs au dossier AllergyFinder_AI.
3. Copier **le contenu de ce dossier de mise à jour** dans votre dossier AllergyFinder_AI existant. Autoriser le remplacement des fichiers du même nom listés ci-dessous. Ne pas créer un dossier AllergyFinder_AI dans un autre AllergyFinder_AI.
4. Le fichier `services/restaurants.py` n'est pas dans la mise à jour : conservez votre correction Overpass (URL, User-Agent et gestion des erreurs).
5. `database/db.py`, `data/profile.sqlite3`, le GPS et les données de votre profil ne sont pas modifiés.
6. Dans le terminal VS Code, à la racine du projet (le dossier où se trouve app.py), avec votre venv activé :
```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
Sans activation, vous pouvez utiliser `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` puis `.\.venv\Scripts\python.exe -m streamlit run app.py`.
Pour une installation neuve, Python 3.11 ou 3.12 est recommandé ; `python -m venv .venv`.

## Nouvelle architecture et responsabilités

Membre 1 :
- services/http_client.py : téléchargement limité, requêtes HTTP(S), robots.txt, erreurs.
- services/menu_search.py : découverte des liens de menu sur les sites des restaurants.
- services/menu_extractor.py : extraction BeautifulSoup, JSON-LD et PyMuPDF, texte saisi.
- services/menu_scraper.py : orchestration et séparation réelle / fictive.

Membre 2 :
- ai/preprocessing.py : nettoyage et normalisation Pandas.
- ai/allergen_detection.py : spaCy blank("fr") + PhraseMatcher et dictionnaire FR/EN.
- ai/recommendation.py : analyse personnalisée, classement NumPy.
- ai/evaluation.py : précision, rappel et F1 sur corpus fictif.
- data/allergenes.json : lexique initial extensible.
- data/menus_demo.json : menus fictifs pour les cinq restaurants Démo A–E.
- data/evaluation_demo.json : exemples annotés artificiels, non cliniques.

Intégration commune :
- ui/resultats.py : actions de récupération, analyse, affichage de textes et preuves, score, carte.
- ui/recherche.py : identifiant de recherche pour séparer les états des menus.
- ui/accueil.py, ui/profil.py, app.py : libellés de phase 2.
- services/carte.py : statut du menu dans les repères.
- requirements.txt : dépendances des deux phases.
- tests/test_phase2.py, tests/test_app.py, tests/test_services.py : tests.
- ai/__init__.py, ai/README.md : documentation.

Le dossier complet alternatif fournit également tous les anciens modules dans leur état initial, avec correction Overpass dans services/restaurants.py ; il n'est pas destiné à écraser votre dossier personnalisé. Son profil SQLite est vierge (créé au besoin).

## Fonctionnement
1. Ouvrir Profil allergique, choisir par exemple Lait, Arachides et un ingrédient personnalisé tel que kiwi, valider.
2. Recherche : mode Démonstration, lancer la recherche et voir les résultats.
3. Cliquer sur "Analyser les menus fictifs" : cinq menus fictifs sont analysés ; consulter les détails.
4. Pour les vrais restaurants, sélectionner le mode OpenStreetMap et lancer une recherche. Dans Résultats, sélectionner jusqu'à cinq restaurants et cliquer sur "Rechercher et analyser les menus".
5. Le système utilise d'abord les liens de menu OSM, puis le site Web OSM. Il repère des liens de carte/menu (HTML ou PDF), en respectant robots.txt. Si aucun lien n'est disponible, il signale l'indisponibilité : pas de scraping des moteurs de recherche, pas d'invention de menu. On peut fournir volontairement une URL publique ou coller un texte du menu dans l'interface.
6. La collecte n'envoie pas le profil allergique aux sites. Les résultats sont gardés en session ; seuls les profils enregistrés volontairement restent en SQLite.
7. Revenir au profil et le modifier : l'analyse textuelle des données déjà récupérées est recalculée avec le nouveau profil, sans téléchargement supplémentaire.
8. Le tableau distingue les plats structurés des extraits HTML/PDF ainsi que les sources et les indices NLP. Les extraits ne sont pas rattachés arbitrairement à un plat.

## Contrat des données
Phase 1 : les restaurants ont id, name, latitude, longitude, distance_km, cuisine, address, website, menu_url et source. Les champs source ("demo" ou "openstreetmap") et id doivent être conservés.
Phase 2 : menu_sources est stocké dans st.session_state.search et indexé par id. La source contient records, state, note, urls, kind et retrieved_at. Exemple de record **fictif** :
```json
{
  "plat": "Pizza mozzarella",
  "description": "Tomates, mozzarella, basilic",
  "source_url": null,
  "source_kind": "demo",
  "record_type": "dish",
  "page": null
}
```
Chaque résultat enrichi comporte menu (records + findings, profile_findings, status, informative), analysis_status, recommendation_score et score_components. Aucune valeur de sécurité n'est calculée.

## NLP, statuts et score
PhraseMatcher reconnaît les expressions connues par tokens après normalisation des accents et de la casse, y compris les termes personnalisés exacts. Pas de modèle statistique entraîné, pas de téléchargement de modèle spaCy : spacy.blank("fr") crée un tokenizer, et les règles font la détection. Le lexique est volontairement initial FR/EN ; l'arabe, les variantes et les recettes complexes restent à traiter.
- mention_detected : mention ou trace potentielle liée au profil.
- uncertain_claim : déclaration d'absence ou contexte ambigu ("sans lait", "lait de coco").
- not_mentioned : terme non retrouvé dans une description exploitable ; absence non vérifiée.
- insufficient : description manquante/ambiguë ou extrait non attribué.
- no_profile : aucun allergène personnalisé renseigné.
Un plat peut contenir des allergènes non cités dans son menu. Les traces et les ingrédients doivent être confirmés par le restaurant.

Le score sur 100 classe l'intérêt de consultation, **pas la compatibilité médicale** :
S = 100 × (0,45 × C + 0,35 × M + 0,20 × D)
- C : proportion d'entrées qui sont des plats avec description exploitable.
- M : proportion d'entrées contenant une mention pertinente au profil (y compris une déclaration/ambiguïté).
- D : max(0, min(1, 1 - distance/rayon)).
Un menu qui mentionne plusieurs allergènes peut être mieux classé parce qu'il fournit des informations utiles à vérifier. Sans profil, score = 100 × (0,80 C + 0,20 D) ; sans texte, pas de score. Ne jamais interpréter le score comme une probabilité de sécurité.

## Tests et évaluation
Tests hors réseau (réponses simulées et données fictives) :
```powershell
python -m unittest discover -s tests -v
```
Évaluation du NLP lexical :
```powershell
python -m ai.evaluation
```
Le corpus contient 14 exemples artificiels annotés et sélectionnés pour le développement. Les métriques micro de catégories de mentions ne mesurent pas les ingrédients réels, la sécurité des repas ni les performances réelles sur les menus marocains. Les contextes ambigus remontent par prudence ; les catégories prévues dans le corpus peuvent différer des catégories signalées pour les termes végétaux. Pour valider scientifiquement, constituer un autre corpus de menus réels annotés et indépendant du dictionnaire.

## Limites et usage responsable
- Pas de moteur de recherche externe intégré. Le lien OSM est parfois absent ; saisie manuelle en secours.
- Le scraping peut être limité par les conditions du site et robots.txt. Pas de contournement des authentifications, paywalls, limitations ou CAPTCHA. Les requêtes HTTP peuvent échouer (SSL, 429, 503, etc.).
- HTML dynamique JavaScript et menus en image/PDF scannés ne sont pas traités. Le PDF textuel est borné aux quinze premières pages et chaque collecte à 60 entrées ; les documents volumineux ou les délais trop longs sont interrompus.
- La reconnaissance de plats est limitée aux structures reconnues (JSON-LD/MenuItem, blocs précis) ; les autres passages restent des extraits. Une carte comportant peu de texte ou des noms inconnus peut entraîner des faux négatifs et faux positifs. L'analyse est indicative.
- Ce logiciel est un prototype local, sans comptes ni isolation multi-utilisateurs. Ne pas le mettre en production : les contrôles d'URL diminuent les risques mais ne constituent pas une protection complète face à un site malveillant, notamment au changement d'adresse DNS. Ne pas publier les données privées SQLite.
- Overpass dépend du réseau et de la disponibilité de l'opérateur. Respectez les délais en cas de 429, sans multiplier les appels.

Références :
- spaCy PhraseMatcher : https://spacy.io/api/phrasematcher
- Food Standards Agency, exemple de catégories d'allergènes et limites de l'information écrite (référence technique, pas un avis juridique marocain) : https://www.food.gov.uk/print/pdf/node/22181
- Les règles du lexique sont des exemples construits pour le projet, pas un dictionnaire exhaustif validé.
- OpenStreetMap : https://www.openstreetmap.org/copyright
