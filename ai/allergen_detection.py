"""NLP lexical multilingue (FR/EN/AR) : spaCy PhraseMatcher + tolérance aux fautes + estimation de plats composés.

Distingue strictement :
- Les ingrédients explicitement déclarés dans le texte (evidence='declared') ou orthographe approchante ('fuzzy').
- Les ingrédients potentiels estimés par règles culinaires (evidence='estimated').

Aucune prédiction d'absence réelle d'allergène n'est jamais formulée.
"""
from difflib import SequenceMatcher
from functools import lru_cache
import json
from pathlib import Path
import re
from ai.preprocessing import normalize, informative_description

# Charge spaCy + PhraseMatcher uniquement s'il est disponible et autorisé par l'OS
# (ex. certaines politiques Windows Application Control bloquent les DLL blis/thinc).
try:
    import spacy
    from spacy.matcher import PhraseMatcher
    SPACY_AVAILABLE = True
    SPACY_ERROR = None
except (ImportError, OSError) as _spacy_exc:
    spacy = None
    PhraseMatcher = None
    SPACY_AVAILABLE = False
    SPACY_ERROR = str(_spacy_exc)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DICTIONARY = DATA_DIR / "allergenes.json"
COMPOUND_DISHES = DATA_DIR / "compound_dishes.json"

_TRACE_PATTERN = re.compile(
    r"\b(?:"
    r"traces?(?: possibles?)? (?:de\b|d'|of\b)|"
    r"peut contenir(?: des traces? (?:de\b|d')| des\b)?|"
    r"may contain(?: traces? of\b)?|"
    r"possible presence (?:de\b|d'|of\b)|"
    r"atelier utilisant\b|"
    r"processed in a facility with\b|"
    r"قد يحتوي على|آثار"
    r")"
)

_NEGATION_PATTERN = re.compile(
    r"\b(?:"
    r"sans\b|no\b|without\b|free of\b|exempt(?:e|s)? (?:de\b|d')|"
    r"ne contient pas(?: de\b| d')?|does not contain\b|"
    r"garanti sans\b|بدون|خالي من|لا يحتوي على"
    r")"
)

# Séparateurs de clauses : un point ou virgule coupe la portée d'une négation (sauf énumération directe "sans X, Y" ou "sans X ni Y").
_HARD_SPLIT = re.compile(r"[;.!?\n]+")
_CLAUSE_CONTINUE = re.compile(r"^\s*(?:et|or|and|ni|d'|de|des|du|of|و|أو)\b")


def profile_terms(profile):
    """Retourne la liste dédupliquée des allergènes sélectionnés + personnalisés."""
    profile = profile or {}
    values = list(profile.get("allergens") or [])
    values += [v.strip() for v in (profile.get("custom_allergens") or "").split(",") if v.strip()]
    return list(dict.fromkeys(v for v in values if normalize(v)))


@lru_cache(maxsize=1)
def _dictionary():
    raw = json.loads(DICTIONARY.read_text(encoding="utf-8"))
    return {k: list(dict.fromkeys(v)) for k, v in raw.items() if not k.startswith("_")}


@lru_cache(maxsize=1)
def _compound_dishes():
    if not COMPOUND_DISHES.exists():
        return {}
    raw = json.loads(COMPOUND_DISHES.read_text(encoding="utf-8"))
    out = {}
    for dish, info in raw.items():
        if dish.startswith("_"):
            continue
        norm_dish = normalize(dish)
        if norm_dish and isinstance(info, dict):
            out[norm_dish] = {
                "display": dish,
                "allergens": list(info.get("allergens") or []),
                "note": info.get("note", ""),
            }
    return out


@lru_cache(maxsize=1)
def _nlp():
    if not SPACY_AVAILABLE:
        return None
    return spacy.blank("fr")


@lru_cache(maxsize=1)
def _fuzzy_vocab():
    """Index des tokens simples (>= 6 caractères, latins) pour la détection approchante."""
    vocab = {}
    for label, words in _dictionary().items():
        for word in words:
            nw = normalize(word)
            if " " not in nw and len(nw) >= 6 and nw.isascii() and nw.isalpha():
                vocab.setdefault(nw, label)
    return vocab


def _clause_prefix(text, start_char):
    """Extrait le fragment de contexte précédant immédiatement la correspondance."""
    before = text[max(0, start_char - 75):start_char].lower()
    # Coupe sur les séparateurs forts (. ; ! ? \n)
    clause = _HARD_SPLIT.split(before)[-1].strip()
    return clause


def _is_in_scoped_list(clause, marker_pattern):
    """Vérifie si un marqueur (trace/négation) couvre le terme courant (ex: 'sans lait ni gluten', 'traces de lait et d'arachides')."""
    matches = list(marker_pattern.finditer(clause))
    if not matches:
        return False
    tail = clause[matches[-1].end():].strip()
    if not tail:
        return True
    # Si le texte restant après le marqueur ne contient que des connecteurs d'énumération ou des mots courts liés
    if re.fullmatch(r"(?:de |d'|des |du |le |la |les |of |the |a |an )?", tail):
        return True
    # Ex: "sans lait ni ", "traces de lait et d'", "traces de lait, "
    if re.search(r"(?:\bni|\bet|\band|\bor|\bou|,|/|&)\s*(?:de |d'|des |du |of )?\s*$", tail):
        # On vérifie que la clause reste courte (< 45 chars après le marqueur)
        return len(tail) <= 45
    return False


def _context(text, start_char, end_char, term, label):
    """Détermine prudemment le contexte textuel autour d'une mention d'allergène."""
    clause = _clause_prefix(text, start_char)
    after = text[end_char:end_char + 32].lower()

    # 1. Contextes ambigus d'ingrédients végétaux / farines sans gluten (lait de coco, beurre de cacao, farine de lupin...)
    if label == "Lait":
        if term in ("lait", "creme", "beurre") and re.match(
            r"^\s*(?:de |d')?(?:coco|amande|soja|avoine|riz|cacao|cacahuete|arachide|karite|noisette|chanvre|epautre)\b",
            after,
        ):
            return "ambiguous"
        if term in ("milk", "cream", "butter") and re.search(
            r"\b(coconut|almond|soy|oat|rice|peanut|cocoa|shea|hazelnut|cashew)\s*$",
            clause,
        ):
            return "ambiguous"
    if label == "Blé / céréales contenant du gluten":
        if term == "farine" and re.match(
            r"^\s*(?:de |d')?(?:lupin|riz|mais|sarrasin|pois chiche|pois chiches|chataigne|amande|coco|tapioca|manioc|quinoa|millet|lentille|soja|lin)\b",
            after,
        ):
            return "ambiguous"
        if term == "flour" and re.search(
            r"\b(rice|corn|maize|buckwheat|chickpea|almond|coconut|lupin|lupine|chestnut|tapioca|cassava|quinoa|soy)\s*$",
            clause,
        ):
            return "ambiguous"

    # 2. Traces possibles / contamination croisée déclarée
    if _is_in_scoped_list(clause, _TRACE_PATTERN):
        return "trace"

    # 3. Déclaration d'absence ("sans lait", "gluten-free", "sans lait ni gluten")
    if _is_in_scoped_list(clause, _NEGATION_PATTERN) or re.match(r"^[- ]free\b", after):
        return "absence_claim"

    # 4. Mention directe
    return "mention"


def _damerau_within_one(a, b):
    """Retourne True si la distance d'édition est <= 1 (rapide pour fautes courantes)."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diffs = [i for i in range(la) if a[i] != b[i]]
        if len(diffs) == 1:
            return True
        if len(diffs) == 2 and diffs[1] == diffs[0] + 1:
            return a[diffs[0]] == b[diffs[1]] and a[diffs[1]] == b[diffs[0]]
        return False
    # Insertion/suppression simple
    short, long_ = (a, b) if la < lb else (b, a)
    i = j = skipped = 0
    while i < len(short) and j < len(long_):
        if short[i] == long_[j]:
            i += 1
            j += 1
        elif skipped == 0:
            skipped = 1
            j += 1
        else:
            return False
    return True


def _strip_arabic_prefix(token):
    """Retire les préfixes arabes courants (و، ب، ل، ك، ال) pour un appariement lexical plus fiable."""
    if not any("\u0600" <= c <= "\u06FF" for c in token):
        return []
    variants = [token]
    for pref in ("وال", "بال", "كال", "لال", "فال", "ال", "و", "ب", "ل", "ك", "ف"):
        if token.startswith(pref) and len(token) - len(pref) >= 2:
            stripped = token[len(pref):]
            variants.append(stripped)
            if stripped.startswith("ال") and len(stripped) - 2 >= 2:
                variants.append(stripped[2:])
    return list(dict.fromkeys(variants))


class AllergenDetector:
    """Détecteur lexical spaCy PhraseMatcher + tolérance typographique + inférence de plats composés."""

    def __init__(self, profile=None):
        self.selected = profile_terms(profile)
        self.dictionary = _dictionary()
        self.compounds = _compound_dishes()
        self.nlp = _nlp()
        self.engine = "spacy" if self.nlp is not None else "regex"
        self.matcher = PhraseMatcher(self.nlp.vocab, attr="LOWER") if self.nlp is not None else None

        labels = {normalize(k): k for k in self.dictionary}
        self.selected_labels = set()
        self.custom_labels = {}

        for item in self.selected:
            canonical = labels.get(normalize(item))
            if not canonical:
                canonical = f"Autre : {item}"
                self.custom_labels[canonical] = [item]
            self.selected_labels.add(canonical)

        self._exact_arabic = {}
        self._regex_patterns = []
        full_dictionary = {**self.dictionary, **self.custom_labels}
        for label, words in full_dictionary.items():
            patterns = []
            seen_words = set()
            for word in words:
                nw = normalize(word)
                if not nw or nw in seen_words:
                    continue
                seen_words.add(nw)
                if any("\u0600" <= c <= "\u06FF" for c in nw):
                    self._exact_arabic[nw] = label
                elif self.matcher is not None:
                    patterns.append(self.nlp.make_doc(nw))
                else:
                    self._regex_patterns.append((
                        label,
                        nw,
                        re.compile(r"(?<!\w)" + re.escape(nw) + r"(?!\w)"),
                    ))
            if self.matcher is not None and patterns:
                self.matcher.add(label, patterns)

        # Pré-compile les regex pour les plats composés (estimation IA séparée)
        self._compound_patterns = [
            (re.compile(r"(?<!\w)" + re.escape(norm_dish) + r"(?!\w)"), info)
            for norm_dish, info in self.compounds.items()
        ]
        self._fuzzy_vocab = _fuzzy_vocab()

    def _detect_declared(self, norm):
        """Détecte les mentions explicitement présentes dans le texte via spaCy PhraseMatcher (ou regex), arabe et fuzzy."""
        findings = []
        seen = set()
        matched_spans = []

        # 1. spaCy PhraseMatcher (si autorisé/disponible) sinon moteur regex compilé équivalent
        if self.matcher is not None:
            doc = self.nlp.make_doc(norm)
            for mid, start, end in self.matcher(doc):
                label = self.nlp.vocab.strings[mid]
                span = doc[start:end]
                matched_spans.append((span.start_char, span.end_char))
                context = _context(norm, span.start_char, span.end_char, span.text, label)
                key = (label, span.text, context, "declared")
                if key not in seen:
                    seen.add(key)
                    findings.append({
                        "allergene": label,
                        "terme": span.text,
                        "contexte": context,
                        "evidence": "declared",
                        "profil": label in self.selected_labels,
                    })
        else:
            for label, _nw, pattern in self._regex_patterns:
                for match in pattern.finditer(norm):
                    s_char, e_char = match.start(), match.end()
                    term = match.group()
                    matched_spans.append((s_char, e_char))
                    context = _context(norm, s_char, e_char, term, label)
                    key = (label, term, context, "declared")
                    if key not in seen:
                        seen.add(key)
                        findings.append({
                            "allergene": label,
                            "terme": term,
                            "contexte": context,
                            "evidence": "declared",
                            "profil": label in self.selected_labels,
                        })

        # 2. Appariement arabe avec suppression de préfixes (ال, و, ب...)
        for match in re.finditer(r"[\u0600-\u06FF]+", norm):
            tok = match.group()
            for var in _strip_arabic_prefix(tok):
                label = self._exact_arabic.get(var)
                if label:
                    context = _context(norm, match.start(), match.end(), tok, label)
                    key = (label, tok, context, "declared")
                    if key not in seen:
                        seen.add(key)
                        findings.append({
                            "allergene": label,
                            "terme": tok,
                            "contexte": context,
                            "evidence": "declared",
                            "profil": label in self.selected_labels,
                        })
                    break

        # 3. Tolérance aux fautes d'orthographe (distance d'édition <= 1 sur mots latins >= 6 chars)
        for match in re.finditer(r"\b[a-z]{6,}\b", norm):
            s_char, e_char = match.start(), match.end()
            # Ignore les tokens déjà couverts par une correspondance exacte
            if any(ms <= s_char and e_char <= me for ms, me in matched_spans):
                continue
            token = match.group()
            if token in self._fuzzy_vocab:
                continue
            for vocab_word, label in self._fuzzy_vocab.items():
                if _damerau_within_one(token, vocab_word) and SequenceMatcher(None, token, vocab_word).ratio() >= 0.84:
                    context = _context(norm, s_char, e_char, vocab_word, label)
                    key = (label, f"{token} (~{vocab_word})", context, "fuzzy")
                    if key not in seen:
                        seen.add(key)
                        findings.append({
                            "allergene": label,
                            "terme": f"{token} (~{vocab_word})",
                            "contexte": context,
                            "evidence": "declared",
                            "match_type": "fuzzy",
                            "profil": label in self.selected_labels,
                        })
                    break

        return sorted(findings, key=lambda f: (f["allergene"], f["terme"], f["contexte"]))

    def _detect_estimated(self, norm, declared_findings):
        """Estime des allergènes potentiels issus de plats/préparations composés non détaillés.

        Ces éléments restent strictement séparés des ingrédients explicitement déclarés.
        """
        already_declared_labels = {
            f["allergene"] for f in declared_findings if f["contexte"] in ("mention", "trace")
        }
        estimated = []
        seen = set()
        for pattern, info in self._compound_patterns:
            match = pattern.search(norm)
            if not match:
                continue
            # Vérifie s'il y a une négation directe sur le plat lui-même (ex: non pertinent, mais conservatif)
            term = match.group()
            for allergen in info["allergens"]:
                if allergen in already_declared_labels:
                    continue
                key = (allergen, term)
                if key in seen:
                    continue
                seen.add(key)
                estimated.append({
                    "allergene": allergen,
                    "terme": term,
                    "contexte": "estimated",
                    "evidence": "estimated",
                    "note": info.get("note", "Ingrédient courant dans cette préparation."),
                    "profil": allergen in self.selected_labels,
                })
        return sorted(estimated, key=lambda f: (f["allergene"], f["terme"]))

    def detect(self, text):
        """Retourne les mentions explicitement déclarées (ou approchantes) d'allergènes."""
        norm = normalize(text)
        if not norm:
            return []
        return self._detect_declared(norm)

    def detect_with_estimates(self, text):
        """Retourne (declared_findings, estimated_findings) pour distinguer fait déclaré vs estimation IA."""
        norm = normalize(text)
        if not norm:
            return [], []
        declared = self._detect_declared(norm)
        estimated = self._detect_estimated(norm, declared)
        return declared, estimated

    def analyze(self, row):
        """Analyse un plat ou un extrait en distinguant déclarations explicites, estimations et incertitudes."""
        text = row.get("text_normalized") or f"{row.get('plat', '')} ; {row.get('description', '')}"
        findings, estimated_findings = self.detect_with_estimates(text)
        matches = [f for f in findings if f["profil"]]
        estimated_matches = [f for f in estimated_findings if f["profil"]]
        informative = informative_description(row.get("description")) and row.get("record_type") == "dish"
        contexts = {f["contexte"] for f in matches}

        if not self.selected_labels:
            status = "no_profile"
        elif contexts & {"mention", "trace"}:
            status = "mention_detected"
        elif contexts or estimated_matches:
            status = "uncertain_claim"
        elif not informative:
            status = "insufficient"
        else:
            status = "not_mentioned"

        return {
            **row,
            "findings": findings,
            "estimated_findings": estimated_findings,
            "profile_findings": matches,
            "estimated_profile_findings": estimated_matches,
            "status": status,
            "informative": informative,
        }
