# AllergyFinder AI — Design System

## 1. Identité de marque

- **Nom :** AllergyFinder AI
- **Slogan :** `DISCOVER MORE. WORRY LESS.`
- **Positionnement :** Gastronomie responsable, transparence alimentaire et intelligence artificielle explicable.
- **Logo :** Symbole vectoriel SVG (`ui/theme.py` → `logo_svg()`) combinant :
  - Un **bouclier** fin (protection & vigilance, sans promesse de garantie médicale).
  - Une **feuille botanique** (nature, alimentation fraîche).
  - Un **nœud connecté discret** (analyse IA & traitement du langage naturel).

---

## 2. Palette chromatique officielle

| Rôle | Couleur | Code HEX | Usage |
| --- | --- | --- | --- |
| Primaire | Vert émeraude | `#103D32` | Barre latérale, boutons principaux, titres, marqueurs conformes |
| Accent | Champagne | `#C5A46D` | Bordures fines, filets, slogans, badges de distinction |
| Arrière-plan | Blanc ivoire | `#F8F5ED` | Fond éditorial principal de l’application |
| Texte principal | Noir doux | `#202A25` | Corps de texte, tableaux, fiches restaurants |
| Texte secondaire | Vert ardoise doux | `#5A6660` | Métadonnées, sous-titres, légendes |
| Surface | Blanc pur | `#FFFFFF` | Cartes, KPI, graphiques Plotly |

### Couleurs d’alerte accessibles (allergènes)

| Statut | Texte | Fond | Bordure |
| --- | --- | --- | --- |
| Allergène déclaré | `#9B2C2C` | `#FDF2F2` | `#E5B4B4` |
| Allergène potentiel à vérifier / estimation | `#9A5B0A` | `#FEF8EA` | `#E6CA8E` |
| Aucun allergène sélectionné mentionné | `#10523D` | `#EFF7F4` | `#A4CBB9` |
| Informations insuffisantes / Menu indisponible | `#4B5563` | `#F3F4F6` | `#D1D5DB` |

---

## 3. Typographie

- **Titres & display :** `Playfair Display` (Google Fonts, fallback `Georgia, serif`)
  - `h1` : `2.35rem` / `700`
  - `h2` : `1.55rem` / `600`
  - `h3` : `1.20rem` / `600`
- **Corps & UI :** `Poppins` (Google Fonts, fallback `system-ui, sans-serif`)
  - Corps : `0.92–0.97rem`, interligne `1.6`
  - Eyebrows / labels : `0.72–0.78rem`, capitales, espacement `0.12–0.18em`

---

## 4. Composants graphiques centralisés (`ui/theme.py`)

- `inject_css()` : Feuille de style globale appliquée sur toutes les pages.
- `page_header(eyebrow, title, subtitle)` : En-tête éditorial homogène.
- `badge(text, kind)` : Badges accessibles (`danger`, `warn`, `ok`, `gold`, `info`).
- `disclaimer(text)` : Bandeau de prudence non alarmiste mais systématique.
- `footer()` : Pied de page institutionnel AllergyFinder AI + attribution OpenStreetMap.
- Cartes KPI (`[data-testid="stMetric"]`) : Ombres légères, bordure champagne, valeur en Playfair Display.
- Boutons primaires vert émeraude avec dégradé subtil et transition au survol (`translateY(-1px)`).
- Responsive mobile & tablette (`@media (max-width: 768px)`).
- Visuel Hero local (`assets/hero_gastronomy.jpg`) intégré en data URI base64 (fonctionne hors ligne, aucun lien cassé).

---

## 5. Règles éditoriales de sécurité

- Ne **jamais** utiliser « 100 % sûr », « sans risque » ou « garanti sans allergènes ».
- Toujours distinguer visuellement :
  - **Ingrédients / allergènes explicitement déclarés** (`danger` / `warn`)
  - **Ingrédients potentiels estimés par l’IA** (`warn`)
- Un restaurant sans menu analysé ou indisponible est affiché en ardoise neutre et **jamais** présenté comme compatible par défaut.
