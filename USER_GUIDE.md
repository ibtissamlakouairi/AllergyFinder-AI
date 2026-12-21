# Guide d’utilisation — AllergyFinder AI

## 1. Démarrage rapide

```powershell
# Activer l’environnement virtuel
.\.venv\Scripts\Activate.ps1

# Lancer l’application
python -m streamlit run app.py
```

Ouvrez ensuite l’adresse affichée dans le terminal (par défaut `http://localhost:8501`).

---

## 2. Parcours étape par étape

### Étape 1 — Page d’accueil
Découvrez la présentation d’AllergyFinder AI, le fonctionnement en trois étapes et cliquez sur **« Explorer les restaurants »** ou **« Configurer mon profil »**.

### Étape 2 — Profil allergique
- Cliquez sur les **cartes interactives** des 14 allergènes majeurs (Arachides, Lait, Œufs, Blé / Gluten, Soja, Fruits à coque, Poissons, Crustacés, Mollusques, Sésame, Moutarde, Céleri, Lupin, Sulfites).
- Ajoutez des **allergènes personnalisés** séparés par des virgules (ex. `kiwi, ail, coriandre`).
- Cochez optionnellement **« Enregistrer sur cet ordinateur (SQLite) »** pour conserver votre profil sur un ordinateur personnel.
- Cliquez sur **« Valider le profil »**.

### Étape 3 — Recherche
- **Option A (GPS) :** cliquez sur *« Utiliser ma position GPS »* et autorisez le navigateur. En cas de refus ou d’indisponibilité, utilisez l’Option B.
- **Option B (Ville) :** saisissez une ville (ex. `Rabat`, `Casablanca`, `Marrakech`, `Paris`) ou utilisez les raccourcis rapides.
- Choisissez le **rayon de recherche** (250 m à 5 000 m).
- Sélectionnez la **source** :
  - *Démonstration (fictive)* : 5 restaurants et menus fictifs complets pour tester hors ligne.
  - *Restaurants réels (OpenStreetMap)* : recherche réelle via Overpass API (aucune clé API requise).
- Cliquez sur **« Lancer la recherche »** puis **« Voir les résultats »**.

### Étape 4 — Résultats & carte interactive
- En mode démo, cliquez sur **« Analyser les menus fictifs »**.
- En mode réel, sélectionnez jusqu’à 10 restaurants puis cliquez sur **« Rechercher et analyser les menus »**.
- Vous pouvez également ajouter manuellement une URL publique de menu ou coller son texte (`Plat | description`).
- Utilisez les **filtres** (cuisine, disponibilité) et le **tri** (priorité documentaire ou distance) — la carte Folium se synchronise instantanément.

### Étape 5 — Détails du restaurant
Cliquez sur **« Consulter le menu analysé »** sur n’importe quelle carte restaurant pour consulter :
- La source et la date de récupération (UTC).
- Chaque plat / extrait avec son **statut clair** (*Allergène déclaré*, *Allergène potentiel à vérifier*, *Aucun allergène sélectionné mentionné*, *Informations insuffisantes*, *Menu indisponible*).
- La séparation stricte entre **ingrédients explicitement déclarés** et **ingrédients potentiels estimés par l’IA**.
- Les recommandations de vérification à poser au restaurant.

### Étape 6 — Tableau de bord
Consultez les indicateurs calculés sur les données réelles de la session : nombre de restaurants, menus récupérés, plats analysés, mentions allergènes, taux de disponibilité et graphiques interactifs Plotly.

### Étape 7 — Assistant IA
Posez des questions en langage naturel sur les restaurants analysés, vos alertes allergènes ou la fiabilité des sources. L’assistant fonctionne localement sans clé API et signale systématiquement les incertitudes.

---

## 3. Rappel de prudence

AllergyFinder AI est un outil d’aide à la lecture et au repérage documentaire. Il ne remplace **jamais** la confirmation directe auprès du personnel de cuisine concernant les ingrédients exacts et les contaminations croisées.
