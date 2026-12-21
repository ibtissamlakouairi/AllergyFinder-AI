"""Évaluation des catégories de mentions sur un petit corpus artificiel annoté.
Ne mesure ni la sécurité alimentaire, ni la présence réelle d'allergènes."""
import json
import time
from pathlib import Path
from ai.allergen_detection import AllergenDetector

CORPUS = Path(__file__).resolve().parents[1] / "data" / "evaluation_demo.json"
EXTENDED_CORPUS = Path(__file__).resolve().parents[1] / "data" / "evaluation_extended.json"


def evaluate(corpus=None, exclude_ambiguous=False):
    corpus = corpus if corpus is not None else json.loads(CORPUS.read_text(encoding="utf-8"))
    detector = AllergenDetector()
    tp = fp = fn = 0
    examples = []
    started = time.perf_counter()
    for item in corpus:
        expected = set(item["expected"])
        findings = detector.detect(item["text"])
        if exclude_ambiguous:
            findings = [f for f in findings if f["contexte"] != "ambiguous"]
        predicted = {f["allergene"] for f in findings}
        tp += len(expected & predicted)
        fp += len(predicted - expected)
        fn += len(expected - predicted)
        if expected != predicted:
            examples.append({
                "text": item["text"],
                "expected": sorted(expected),
                "predicted": sorted(predicted),
                "contexts": {f["allergene"]: f["contexte"] for f in findings},
            })
    elapsed_ms = (time.perf_counter() - started) * 1000
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "examples": len(corpus),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "elapsed_ms": round(elapsed_ms, 2),
        "mismatches": examples,
    }


if __name__ == "__main__":
    print("=== Corpus initial (evaluation_demo.json) ===")
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
    if EXTENDED_CORPUS.exists():
        ext = json.loads(EXTENDED_CORPUS.read_text(encoding="utf-8"))
        print("\n=== Corpus étendu FR/EN/AR/fautes (hors ambiguïtés végétales) ===")
        print(json.dumps(evaluate(ext, exclude_ambiguous=True), ensure_ascii=False, indent=2))
