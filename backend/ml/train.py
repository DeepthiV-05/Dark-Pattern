from pathlib import Path
import json
import sys
import joblib
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score, f1_score

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "dataset.tsv"
MODEL_DIR = ROOT / "backend" / "models"
REPORTS = ROOT / "reports"


def main():
    if not DATA.exists():
        raise SystemExit(f"Dataset not found: {DATA}")
    df = pd.read_csv(DATA, sep="\t")
    required = {"text", "label"}
    if not required.issubset(df.columns):
        raise SystemExit(f"Expected columns {sorted(required)}; found {list(df.columns)}")
    df = df.dropna(subset=["text", "label"]).copy()
    df["text"] = df["text"].astype(str).str.strip()
    df = df[df["text"].str.len() > 0]
    # The source's binary label is the primary supervised task; category labels are preserved for later experiments.
    df["label"] = df["label"].astype(int)
    # Conservative exact duplicate handling; retain one example per identical text/label.
    df = df.drop_duplicates(subset=["text", "label"])
    X_train, X_test, y_train, y_test = train_test_split(df["text"], df["label"], test_size=0.2, random_state=42, stratify=df["label"])
    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1,2), min_df=1, max_features=50000, strip_accents="unicode")),
        ("classifier", LogisticRegression(max_iter=2000, class_weight="balanced", random_state=42))
    ])
    pipeline.fit(X_train, y_train)
    predictions = pipeline.predict(X_test)
    report = {
        "dataset": str(DATA.relative_to(ROOT)), "task": "binary classification using source label column",
        "rows_after_cleaning_and_exact_deduplication": int(len(df)), "train_rows": int(len(X_train)), "test_rows": int(len(X_test)),
        "label_distribution": {str(k): int(v) for k,v in df["label"].value_counts().sort_index().items()},
        "accuracy": float(accuracy_score(y_test, predictions)), "macro_f1": float(f1_score(y_test, predictions, average="macro")),
        "classification_report": classification_report(y_test, predictions, output_dict=True, zero_division=0),
        "confusion_matrix_labels_0_then_1": confusion_matrix(y_test, predictions, labels=[0,1]).tolist(),
        "note": "Random stratified split; if page_id groups contain correlated samples, use a grouped split before treating this as a final research result. Binary labels do not map directly to DarkGuard's five target categories."
    }
    MODEL_DIR.mkdir(parents=True, exist_ok=True); REPORTS.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": pipeline, "classes": list(pipeline.classes_), "version": "baseline-v1"}, MODEL_DIR / "text_baseline.joblib")
    (REPORTS / "baseline_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k not in ("classification_report",)}, indent=2))
    print("Saved model:", MODEL_DIR / "text_baseline.joblib")
    print("Saved report:", REPORTS / "baseline_evaluation.json")

if __name__ == "__main__": main()
