# Scénario de démonstration devant un professeur ou un jury (`DEMO_GUIDE.md`)

**Durée conseillée :** 5 à 7 minutes.  
**Objectif :** montrer une application réellement fonctionnelle, transparente, sécurisée et visuellement haut de gamme.

---

## Préparation (1 minute avant la soutenance)

1. Lancer l’application :
   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app.py
   ```
2. Vérifier que la connexion Internet est active si vous prévoyez la démonstration en direct sur **Rabat (OpenStreetMap)**. Le mode **Démonstration** garantit un repli 100 % fiable hors ligne.

---

## Déroulé minute par minute

### 1. Accueil & Identité visuelle (30 s)
- Présenter le problème : difficulté de repérer rapidement les allergènes dans les menus en ligne incomplets ou multilingues.
- Mettre en valeur la refonte visuelle (vert émeraude `#103D32`, champagne `#C5A46D`, ivoire `#F8F5ED`, Playfair Display + Poppins, logo bouclier/feuille/IA).
- Insister sur le principe éthique clé : **l’application ne garantit jamais qu’un plat est « 100 % sûr »**.

### 2. Configuration du profil allergique (45 s)
- Ouvrir **Profil allergique**.
- Sélectionner **Lait** et **Arachides** via les cartes interactives + ajouter `kiwi` en allergène personnalisé.
- Cliquer sur **« Valider le profil »** (mentionner la persistance locale SQLite opt-in et la confidentialité : le profil n’est jamais envoyé aux sites de restaurants).

### 3. Recherche géographique (1 min)
- Ouvrir **Recherche**.
- Montrer le bouton **GPS** puis le raccourci **Rabat** (ville pilote).
- Lancer d’abord le mode **Démonstration (fictive)** pour une analyse instantanée complète, puis montrer optionnellement une requête réelle **OpenStreetMap / Overpass** (Rabat, 1 500 m, jusqu’à 20 restaurants) en expliquant le basculement automatique entre miroirs Overpass.

### 4. Analyse IA, Résultats & Carte interactive (1 min 30 s)
- Cliquer sur **« Analyser les menus fictifs »**.
- Montrer la **carte Folium synchronisée** (marqueurs colorés selon les mentions textuelles, légende intégrée).
- Montrer le **classement multicritère explicable** (30 % complétude, 25 % clarté/compatibilité déclarée, 20 % fiabilité de la source, 10 % fraîcheur, 15 % proximité).
- Filtrer par cuisine et basculer le tri *Priorité de consultation / Distance*.

### 5. Détails du restaurant & distinction Déclaré vs Estimé (1 min)
- Cliquer sur **« Consulter le menu analysé »** sur **Restaurant Démo B** (contient *Pizza mozzarella*, *Pâtes pesto* et *Sorbet citron*).
- Pointer la séparation explicite entre :
  - **Allergènes explicitement déclarés** (ex. *mozzarella*, *parmesan*, *noix de cajou*, *traces de lait*).
  - **Allergènes potentiels estimés par l’IA** (ex. *blé/gluten* via *pâtes/pizza*).
- Montrer un plat avec **informations insuffisantes** (*Sauce maison*, *Composition non précisée*).

### 6. Tableau de bord Plotly & Assistant IA (1 min)
- Ouvrir **Tableau de bord** : commenter les 5 KPI réels et les 3 graphiques Plotly (statuts des plats, allergènes les plus déclarés, décomposition des scores).
- Ouvrir **Assistant IA** : cliquer sur *« Quels plats contiennent des allergènes de mon profil ? »* et montrer la réponse sourcée accompagnée du rappel de prudence.

### 7. Preuve qualité logicielle (30 s — en bonus terminal)
```powershell
python -m pytest tests -v
python -m ai.evaluation
```
- Souligner les **60 tests automatisés réussis** et les métriques NLP (**F1 = 0.927** sur corpus initial avec ambiguïtés volontaires, **F1 = 1.000** sur corpus étendu FR/EN/AR/fautes hors ambiguïtés).

---

## Questions probables du jury

- **« Pourquoi n’utilisez-vous pas un LLM payant pour deviner les allergènes ? »**  
  Pour garantir la reproductibilité, l’explicabilité, la rapidité (~5–10 ms), la confidentialité des profils médicaux et éviter les hallucinations. L’architecture prévoit des variables `.env` optionnelles si une API externe est souhaitée.
- **« Que se passe-t-il si le site du restaurant bloque le scraping ou publie un menu en image ? »**  
  Nous respectons strictement `robots.txt` et la sécurité SSRF. En l’absence de texte exploitable (ex. PDF scanné sans OCR Tesseract installé), le menu est marqué **indisponible** — aucun faux menu n’est jamais généré.
- **« Pourquoi spaCy a-t-il un mode de secours regex ? »**  
  Sur certains postes Windows avec Application Control, la DLL Cython `blis` de `spacy` peut être bloquée par l’OS. Le détecteur charge automatiquement `spacy.blank("fr") + PhraseMatcher` lorsqu’il est autorisé et bascule proprement sur un moteur regex compilé équivalent sinon, garantissant la portabilité.
