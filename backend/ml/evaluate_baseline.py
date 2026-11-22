"""Run a page-grouped 80:20 evaluation of DarkGuard's existing text baseline."""

from __future__ import annotations

import json
import struct
import zlib
from datetime import date
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "dataset.tsv"
REPORTS = ROOT / "reports"
MODEL_PATH = ROOT / "backend" / "models" / "text_baseline_grouped.joblib"
SEED = 42
LABELS = [0, 1]


def write_confusion_png(path: Path, matrix: list[list[int]]) -> None:
    """Write a small labeled confusion-matrix PNG without external image packages."""
    margin, cell = 44, 104
    width = margin + cell * 2 + 8
    height = margin + cell * 2 + 30
    pixels = bytearray([255] * width * height * 3)

    def pixel(x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            offset = (y * width + x) * 3
            pixels[offset : offset + 3] = bytes(color)

    def rect(x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
        for yy in range(y0, y1):
            start = (yy * width + x0) * 3
            end = (yy * width + x1) * 3
            pixels[start:end] = bytes(color) * (x1 - x0)

    # Compact 3x5 glyphs make the class ticks and cell counts readable.
    glyphs = {
        "0": ("111", "101", "101", "101", "111"), "1": ("010", "110", "010", "010", "111"),
        "2": ("111", "001", "111", "100", "111"), "3": ("111", "001", "111", "001", "111"),
        "4": ("101", "101", "111", "001", "001"), "5": ("111", "100", "111", "001", "111"),
        "6": ("111", "100", "111", "101", "111"), "7": ("111", "001", "010", "010", "010"),
        "8": ("111", "101", "111", "101", "111"), "9": ("111", "101", "111", "001", "111"),
        "A": ("010", "101", "111", "101", "101"), "P": ("110", "101", "110", "100", "100"),
        "R": ("110", "101", "110", "101", "101"), "E": ("111", "100", "110", "100", "111"),
        "D": ("110", "101", "101", "101", "110"), "I": ("111", "010", "010", "010", "111"),
        "C": ("011", "100", "100", "100", "011"), "T": ("111", "010", "010", "010", "010"),
        "U": ("101", "101", "101", "101", "111"),
    }

    def draw_text(x: int, y: int, value: str, color=(20, 30, 45), zoom: int = 3) -> None:
        cursor = x
        for char in value.upper():
            glyph = glyphs.get(char)
            if glyph:
                for gy, row in enumerate(glyph):
                    for gx, bit in enumerate(row):
                        if bit == "1":
                            rect(cursor + gx * zoom, y + gy * zoom, cursor + (gx + 1) * zoom, y + (gy + 1) * zoom, color)
                cursor += 4 * zoom

    rect(margin, 0, margin + cell * 2, 3, (30, 52, 74))
    max_value = max(max(row) for row in matrix) or 1
    for actual in range(2):
        draw_text(margin + actual * cell + cell // 2 - 5, 10, str(actual))
        draw_text(10, margin + actual * cell + cell // 2 - 7, str(actual))
        for predicted in range(2):
            value = matrix[actual][predicted]
            intensity = int(245 - 125 * value / max_value)
            color = (intensity, min(255, intensity + 8), min(255, intensity + 3))
            x0 = margin + predicted * cell
            y0 = margin + actual * cell
            rect(x0, y0, x0 + cell - 3, y0 + cell - 3, color)
            text = str(value)
            text_width = len(text) * 12 - 3
            draw_text(x0 + (cell - text_width) // 2, y0 + cell // 2 - 7, text, zoom=3)
    draw_text(margin + 35, height - 16, "PREDICTED", zoom=2)
    raw = bytearray()
    for row in range(height):
        raw.append(0)
        raw.extend(pixels[row * width * 3 : (row + 1) * width * 3])

    def chunk(kind: bytes, payload: bytes) -> bytes:
        body = kind + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">2I5B", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def main() -> None:
    raw = pd.read_csv(DATA, sep="\t")
    required = {"page_id", "text", "label"}
    if not required.issubset(raw.columns):
        raise SystemExit(f"Expected columns {sorted(required)}; found {list(raw.columns)}")
    raw_missing = {str(key): int(value) for key, value in raw.isna().sum().items()}
    raw_exact_duplicates = int(raw.duplicated().sum())
    raw_duplicate_texts = int(raw["text"].duplicated().sum())

    frame = raw.dropna(subset=["page_id", "text", "label"]).copy()
    frame["page_id"] = frame["page_id"].astype(str).str.strip()
    frame["text"] = frame["text"].astype(str).str.strip()
    frame["label"] = pd.to_numeric(frame["label"], errors="coerce")
    frame = frame.dropna(subset=["label"])
    frame = frame[(frame["page_id"] != "") & (frame["text"] != "")]
    if not frame["label"].isin(LABELS).all():
        raise SystemExit("Source label column contains values outside binary labels 0 and 1")
    frame["label"] = frame["label"].astype(int)
    before_dedup = len(frame)
    frame = frame.drop_duplicates(subset=["text", "label"]).reset_index(drop=True)
    if frame["label"].nunique() != 2:
        raise SystemExit("Need both binary classes after cleaning")

    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    train_idx, test_idx = next(splitter.split(frame, frame["label"], groups=frame["page_id"]))
    train, test = frame.iloc[train_idx].copy(), frame.iloc[test_idx].copy()
    train_pages, test_pages = set(train.page_id), set(test.page_id)
    if train_pages & test_pages:
        raise RuntimeError("page_id leakage detected across train and test")

    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=50000, strip_accents="unicode")),
        ("classifier", LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED)),
    ])
    pipeline.fit(train["text"], train["label"])
    predictions = pipeline.predict(test["text"])
    scores = pipeline.predict_proba(test["text"])[:, list(pipeline.classes_).index(1)]
    matrix = confusion_matrix(test["label"], predictions, labels=LABELS).tolist()
    report = classification_report(test["label"], predictions, labels=LABELS, output_dict=True, zero_division=0)
    metrics = {
        "accuracy": float(accuracy_score(test["label"], predictions)),
        "precision_macro": float(precision_score(test["label"], predictions, average="macro", zero_division=0)),
        "precision_weighted": float(precision_score(test["label"], predictions, average="weighted", zero_division=0)),
        "recall_macro": float(recall_score(test["label"], predictions, average="macro", zero_division=0)),
        "recall_weighted": float(recall_score(test["label"], predictions, average="weighted", zero_division=0)),
        "f1_macro": float(f1_score(test["label"], predictions, average="macro", zero_division=0)),
        "f1_weighted": float(f1_score(test["label"], predictions, average="weighted", zero_division=0)),
        "per_class": {str(label): report[str(label)] for label in LABELS},
        "classification_averages": {key: report[key] for key in ("macro avg", "weighted avg")},
        "roc_auc": float(roc_auc_score(test["label"], scores)),
        "pr_auc_average_precision": float(average_precision_score(test["label"], scores)),
        "confusion_matrix_labels_0_then_1": matrix,
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": pipeline, "classes": list(pipeline.classes_), "version": "baseline-v1-grouped"}, MODEL_PATH)
    write_confusion_png(REPORTS / "confusion_matrix.png", matrix)

    today = date.today().isoformat()
    distribution = {str(int(k)): int(v) for k, v in frame.label.value_counts().sort_index().items()}
    train_dist = {str(int(k)): int(v) for k, v in train.label.value_counts().sort_index().items()}
    test_dist = {str(int(k)): int(v) for k, v in test.label.value_counts().sort_index().items()}
    result = {
        "evaluation_date": today,
        "dataset": str(DATA.relative_to(ROOT)),
        "dataset_rows_raw": len(raw),
        "dataset_rows_after_cleaning_and_deduplication": len(frame),
        "rows_removed_by_cleaning_or_deduplication": len(raw) - len(frame),
        "rows_removed_by_exact_text_label_deduplication_after_cleaning": before_dedup - len(frame),
        "missing_values_by_column_raw": raw_missing,
        "exact_duplicate_rows_raw": raw_exact_duplicates,
        "duplicate_text_rows_raw": raw_duplicate_texts,
        "task": "binary classification using source label column; not DarkGuard five-category classification",
        "model_name": "TF-IDF word unigram/bigram + LogisticRegression(class_weight=balanced)",
        "preprocessing": {"text": "strip surrounding whitespace", "tfidf_ngram_range": [1, 2], "tfidf_min_df": 1, "tfidf_max_features": 50000, "tfidf_strip_accents": "unicode", "fit_scope": "TF-IDF vocabulary and weights fit on training partition only"},
        "split": {"method": "first fold of StratifiedGroupKFold(n_splits=5, shuffle=True); approximately 80:20 rows with page_id groups kept intact", "random_seed": SEED, "train_samples": len(train), "test_samples": len(test), "train_page_groups": len(train_pages), "test_page_groups": len(test_pages), "overlapping_page_groups": 0, "train_class_distribution": train_dist, "test_class_distribution": test_dist},
        "class_distribution": distribution,
        "metrics": metrics,
        "limitations": ["This evaluates the source dataset's binary label, not DarkGuard's five-category detector.", "page_id groups do not cross partitions; the dataset contains no explicit domain field, so cross-domain leakage cannot be assessed independently.", "Scores estimate performance on this dataset and split only; they do not establish real-world deployment performance or deception intent."],
    }
    (REPORTS / "evaluation_metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (REPORTS / "classification_report.txt").write_text(
        "DarkGuard grouped binary baseline classification report\n"
        f"Evaluation date: {today}\nModel: {result['model_name']}\n"
        f"Task: {result['task']}\nSplit: {result['split']['method']} (seed {SEED})\n\n"
        + classification_report(test["label"], predictions, labels=LABELS, target_names=["0", "1"], zero_division=0)
        + "\nConfusion matrix (actual rows, predicted columns; labels 0, 1):\n"
        + f"{matrix[0]}\n{matrix[1]}\n"
        + "\nROC-AUC: " + f"{metrics['roc_auc']:.6f}" + "\nPR-AUC (average precision): " + f"{metrics['pr_auc_average_precision']:.6f}" + "\n",
        encoding="utf-8",
    )
    (REPORTS / "evaluation_summary.md").write_text(
        f"# DarkGuard baseline evaluation\n\n**Evaluation date:** {today}  \n**Task:** Binary classification using the source `label` column; this is not a five-category detector.  \n**Model:** {result['model_name']}  \n**Dataset:** `{result['dataset']}` — {len(frame)} rows after cleaning; class distribution `{distribution}`.\n\n"
        f"**Split:** {result['split']['method']}; seed {SEED}; {len(train)} train and {len(test)} test samples; {len(train_pages)} and {len(test_pages)} page groups; zero overlapping groups.\n\n"
        f"**Preprocessing:** stripped surrounding whitespace; TF-IDF unigrams/bigrams, min_df=1, max_features=50,000, unicode accent stripping. Vocabulary and IDF fit on train only. Logistic Regression uses `max_iter=2000`, balanced class weights, random_state={SEED}.\n\n"
        f"**Metrics:** accuracy {metrics['accuracy']:.4f}; macro precision {metrics['precision_macro']:.4f}; weighted precision {metrics['precision_weighted']:.4f}; macro recall {metrics['recall_macro']:.4f}; weighted recall {metrics['recall_weighted']:.4f}; macro F1 {metrics['f1_macro']:.4f}; weighted F1 {metrics['f1_weighted']:.4f}; ROC-AUC {metrics['roc_auc']:.4f}; PR-AUC (average precision) {metrics['pr_auc_average_precision']:.4f}.\n\n"
        f"**Confusion matrix** (actual rows, predicted columns; classes 0, 1): `{matrix}`. Per-class and average metrics are in `classification_report.txt`.\n\n"
        "## Limitations\n\n"
        "- The result is a binary source-label baseline, not a five-category detector.\n"
        "- Page IDs are group-isolated, but the dataset has no explicit domain field to verify domain-level separation.\n"
        "- This is an evaluation on the available dataset and does not establish real-world performance or prove deceptive intent.\n",
        encoding="utf-8",
    )
    print(json.dumps({"metrics": metrics, "split": result["split"], "outputs": [str(REPORTS / name) for name in ("evaluation_metrics.json", "classification_report.txt", "confusion_matrix.png", "evaluation_summary.md")], "model": str(MODEL_PATH)}, indent=2))


if __name__ == "__main__":
    main()
