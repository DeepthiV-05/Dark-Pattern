import json
from pathlib import Path

from app.detection.rules import evaluate_element


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "rule_benchmark.json"
CATEGORIES = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))["categories"]


def run_benchmark():
    results = {}
    for category, groups in CATEGORIES.items():
        counts = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
        for label, cases in ((True, groups["positive"]), (False, groups["negative"])):
            for case in cases:
                findings = evaluate_element({"text": case["text"], "context": case["context"], "visible": True})
                predicted = any(finding["category"] == category for finding in findings)
                key = "tp" if label and predicted else "fn" if label else "fp" if predicted else "tn"
                counts[key] += 1
        precision = counts["tp"] / (counts["tp"] + counts["fp"]) if counts["tp"] + counts["fp"] else 0.0
        recall = counts["tp"] / (counts["tp"] + counts["fn"]) if counts["tp"] + counts["fn"] else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        results[category] = {**counts, "precision": precision, "recall": recall, "f1": f1}
    return results
