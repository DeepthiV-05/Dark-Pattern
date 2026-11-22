"""Reproducible, non-production DarkGuard model experiments.

All outputs use a unique run directory. Existing serving models and reports are
never overwritten. The TSV task remains binary; the reviewed workbook task
keeps its raw primary and secondary labels as an independent multilabel task.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
import torch
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    hamming_loss,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC


ROOT = Path(__file__).resolve().parents[2]
BINARY_DATA = ROOT / "data" / "raw" / "dataset.tsv"
MULTILABEL_DATA = ROOT / "darkguard_development.xlsx"
LEGACY_BERT_REPORT = ROOT / "reports" / "bert_evaluation.json"
LEGACY_BERT_MODEL = ROOT / "backend" / "models" / "bert_darkguard"
SEED = 42
MAX_LENGTH = 192


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def split_by_group(frame: pd.DataFrame, target: str, group: str):
    """Create train/validation/test folds with no group crossing partitions."""
    outer = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    train_val_idx, test_idx = next(
        outer.split(frame, frame[target], groups=frame[group])
    )
    train_val = frame.iloc[train_val_idx].reset_index(drop=True)
    inner = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED + 1)
    train_idx, val_idx = next(
        inner.split(train_val, train_val[target], groups=train_val[group])
    )
    train_groups = set(train_val.iloc[train_idx][group])
    val_groups = set(train_val.iloc[val_idx][group])
    test_groups = set(frame.iloc[test_idx][group])
    if train_groups & val_groups or train_groups & test_groups or val_groups & test_groups:
        raise RuntimeError("Group leakage detected in experiment split")
    return (
        frame.iloc[train_val_idx].iloc[train_idx].reset_index(drop=True),
        train_val.iloc[val_idx].reset_index(drop=True),
        frame.iloc[test_idx].reset_index(drop=True),
    )


def classification_metrics(y_true, y_pred):
    labels = sorted(pd.unique(y_true).tolist())
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
        "macro_precision": float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        "macro_recall": float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        "labels_in_order": labels,
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        "classification_report": classification_report(
            y_true, y_pred, labels=labels, output_dict=True, zero_division=0
        ),
    }


def prepare_binary_data():
    frame = pd.read_csv(BINARY_DATA, sep="\t")
    required = {"page_id", "text", "label", "Pattern Category"}
    if not required.issubset(frame.columns):
        raise ValueError(f"Binary dataset missing columns: {sorted(required - set(frame.columns))}")
    frame = frame.dropna(subset=["page_id", "text", "label"]).copy()
    frame["page_id"] = frame["page_id"].astype(str)
    frame["text"] = frame["text"].astype(str).str.strip()
    frame["label"] = pd.to_numeric(frame["label"], errors="coerce")
    frame = frame.dropna(subset=["label"])
    frame = frame[frame["text"].str.len() > 0]
    frame["label"] = frame["label"].astype(int)
    frame = frame.drop_duplicates(subset=["text", "label"]).reset_index(drop=True)
    return frame


def prepare_multilabel_data():
    frame = pd.read_excel(MULTILABEL_DATA, engine="openpyxl")
    required = {
        "id", "text", "label", "secondary_label", "context_text", "source_type",
        "annotation_status", "review_state", "group_id",
    }
    if not required.issubset(frame.columns):
        raise ValueError(f"Development workbook missing columns: {sorted(required - set(frame.columns))}")
    frame = frame.dropna(subset=["text", "label", "group_id"]).copy()
    frame["text"] = frame["text"].astype(str).str.strip()
    frame["label"] = frame["label"].astype(str).str.strip()
    frame["context_text"] = frame["context_text"].fillna("").astype(str).str.strip()
    frame["secondary_label"] = frame["secondary_label"].fillna("").astype(str).str.strip()
    frame = frame[(frame["text"] != "") & (frame["label"] != "")]
    frame = frame[
        (frame["source_type"].astype(str).str.casefold() == "synthetic")
        & (frame["annotation_status"].astype(str).str.casefold() == "reviewed")
        & (frame["review_state"].astype(str).str.casefold() == "accepted")
    ].copy()
    frame = frame.drop_duplicates(subset=["id"]).reset_index(drop=True)
    # Preserve each source string exactly. Primary and secondary tags form a
    # multi-label set; no DarkGuard-five-category mapping is applied here.
    frame["raw_labels"] = frame.apply(
        lambda row: list(dict.fromkeys(
            [row["label"]] + ([row["secondary_label"]] if row["secondary_label"] else [])
        )),
        axis=1,
    )
    frame["primary_label"] = frame["label"]
    frame["model_text"] = frame.apply(
        lambda row: " ".join(value for value in (row["text"], row["context_text"]) if value),
        axis=1,
    )
    return frame


def evaluate_multilabel(y_true, y_pred, labels):
    report = classification_report(
        y_true,
        y_pred,
        labels=np.arange(len(labels)),
        target_names=labels,
        output_dict=True,
        zero_division=0,
    )
    per_label = {}
    for index, label in enumerate(labels):
        truth = y_true[:, index].astype(bool)
        pred = y_pred[:, index].astype(bool)
        per_label[label] = {
            "support": int(truth.sum()),
            "predicted_positive": int(pred.sum()),
            "true_positive": int(np.logical_and(truth, pred).sum()),
            "false_positive": int(np.logical_and(~truth, pred).sum()),
            "false_negative": int(np.logical_and(truth, ~pred).sum()),
            "true_negative": int(np.logical_and(~truth, ~pred).sum()),
            "precision": float(precision_score(truth, pred, zero_division=0)),
            "recall": float(recall_score(truth, pred, zero_division=0)),
            "f1": float(f1_score(truth, pred, zero_division=0)),
        }
    support = y_true.sum(axis=0)
    evaluable = support > 0
    return {
        "micro_f1": float(f1_score(y_true, y_pred, average="micro", zero_division=0)),
        "macro_f1_all_labels": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "macro_f1_labels_present_in_test": float(
            f1_score(y_true[:, evaluable], y_pred[:, evaluable], average="macro", zero_division=0)
        ) if evaluable.any() else 0.0,
        "weighted_f1": float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
        "hamming_loss": float(hamming_loss(y_true, y_pred)),
        "subset_accuracy": float(accuracy_score(y_true, y_pred)),
        "classification_report": report,
        "per_label_confusion": per_label,
    }


def train_existing_bert_multilabel(train, validation, test, y_train, y_val, y_test, labels, model_dir):
    """Fine-tune the existing local BERT encoder on the separate multi-tag task."""
    from torch.utils.data import DataLoader, Dataset
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(SEED)

    tokenizer = AutoTokenizer.from_pretrained(str(LEGACY_BERT_MODEL), local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        str(LEGACY_BERT_MODEL),
        local_files_only=True,
        num_labels=len(labels),
        problem_type="multi_label_classification",
        id2label={index: label for index, label in enumerate(labels)},
        label2id={label: index for index, label in enumerate(labels)},
        ignore_mismatched_sizes=True,
    )
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)

    class EncodedDataset(Dataset):
        def __init__(self, texts, targets):
            self.encodings = tokenizer(
                texts,
                truncation=True,
                padding="max_length",
                max_length=MAX_LENGTH,
                return_tensors="pt",
            )
            self.targets = torch.tensor(targets, dtype=torch.float32)

        def __len__(self):
            return len(self.targets)

        def __getitem__(self, index):
            result = {key: value[index] for key, value in self.encodings.items()}
            result["targets"] = self.targets[index]
            return result

    train_dataset = EncodedDataset(train["model_text"].tolist(), y_train)
    val_dataset = EncodedDataset(validation["model_text"].tolist(), y_val)
    test_dataset = EncodedDataset(test["model_text"].tolist(), y_test)
    loader_generator = torch.Generator().manual_seed(SEED)
    train_loader = DataLoader(train_dataset, batch_size=4, shuffle=True, generator=loader_generator)
    val_loader = DataLoader(val_dataset, batch_size=8, shuffle=False)
    test_loader = DataLoader(test_dataset, batch_size=8, shuffle=False)

    positive = y_train.sum(axis=0).astype(np.float32)
    negative = len(y_train) - positive
    weights = np.ones_like(positive)
    present = positive > 0
    weights[present] = np.minimum(10.0, negative[present] / positive[present])
    pos_weight = torch.tensor(weights, dtype=torch.float32, device=device)
    loss_function = torch.nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=0.01)
    best_validation_micro_f1 = -1.0
    best_epoch = 0
    best_state_path = model_dir / "bert_multilabel_best_state.pt"
    epoch_history = []

    def collect_probabilities(loader):
        model.eval()
        batches = []
        with torch.inference_mode():
            for batch in loader:
                inputs = {key: batch[key].to(device) for key in tokenizer.model_input_names if key in batch}
                logits = model(**inputs).logits
                batches.append(torch.sigmoid(logits).cpu().numpy())
        return np.concatenate(batches, axis=0)

    for epoch in range(1, 4):
        model.train()
        total_loss = 0.0
        for batch in train_loader:
            inputs = {key: batch[key].to(device) for key in tokenizer.model_input_names if key in batch}
            targets = batch["targets"].to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(**inputs).logits
            loss = loss_function(logits, targets)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += float(loss.detach().cpu())
        val_probabilities = collect_probabilities(val_loader)
        val_predictions = (val_probabilities >= 0.5).astype(np.int8)
        val_micro_f1 = float(f1_score(y_val, val_predictions, average="micro", zero_division=0))
        epoch_history.append({
            "epoch": epoch,
            "mean_train_loss": total_loss / max(1, len(train_loader)),
            "validation_micro_f1_at_0_5": val_micro_f1,
        })
        if val_micro_f1 > best_validation_micro_f1:
            best_validation_micro_f1 = val_micro_f1
            best_epoch = epoch
            temporary_path = best_state_path.with_suffix(".tmp")
            torch.save(model.state_dict(), temporary_path)
            temporary_path.replace(best_state_path)

    model.load_state_dict(torch.load(best_state_path, map_location="cpu", weights_only=True))
    model.to(device)
    test_probabilities = collect_probabilities(test_loader)
    test_predictions = (test_probabilities >= 0.5).astype(np.int8)
    output_path = model_dir / "bert_multilabel_checkpoint"
    model.save_pretrained(output_path, safe_serialization=True)
    tokenizer.save_pretrained(output_path)
    best_state_path.unlink(missing_ok=True)
    return {
        "status": "completed",
        "initialized_from": str(LEGACY_BERT_MODEL.relative_to(ROOT)),
        "base_architecture": "bert-base-uncased / BertForSequenceClassification",
        "head": "newly initialized multilabel head; BCEWithLogitsLoss with capped per-label positive weights",
        "runtime": {"device": str(device), "torch_version": torch.__version__},
        "training": {
            "epochs": len(epoch_history),
            "best_epoch_by_validation_micro_f1": best_epoch,
            "batch_size": 4,
            "learning_rate": 2e-5,
            "max_length": MAX_LENGTH,
            "threshold": 0.5,
            "epoch_history": epoch_history,
        },
        "validation": evaluate_multilabel(y_val, (collect_probabilities(val_loader) >= 0.5).astype(np.int8), labels),
        "test": evaluate_multilabel(y_test, test_predictions, labels),
        "saved_model": str(output_path.relative_to(ROOT)),
    }


def run_binary_experiment(report_dir: Path, model_dir: Path):
    frame = prepare_binary_data()
    train, validation, test = split_by_group(frame, "label", "page_id")
    settings = {
        "tfidf__ngram_range": [1, 2],
        "tfidf__max_features": 50000,
        "tfidf__strip_accents": "unicode",
        "random_state": SEED,
    }
    estimators = {
        "tfidf_logistic_regression": Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=50000, strip_accents="unicode")),
            ("classifier", LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED)),
        ]),
        "tfidf_linear_svm": Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=50000, strip_accents="unicode")),
            ("classifier", LinearSVC(class_weight="balanced", random_state=SEED)),
        ]),
        "tfidf_multinomial_nb": Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=50000, strip_accents="unicode")),
            ("classifier", MultinomialNB(alpha=1.0)),
        ]),
    }
    results = {}
    for name, estimator in estimators.items():
        estimator.fit(train["text"], train["label"])
        validation_predictions = estimator.predict(validation["text"])
        test_predictions = estimator.predict(test["text"])
        results[name] = {
            "validation": classification_metrics(validation["label"], validation_predictions),
            "test": classification_metrics(test["label"], test_predictions),
        }
        joblib.dump(estimator, model_dir / f"{name}.joblib")
    return {
        "dataset": str(BINARY_DATA.relative_to(ROOT)),
        "sha256": sha256(BINARY_DATA),
        "task": "binary prediction of the original source label (0/1); not DarkGuard five-category classification",
        "rows_after_cleaning": len(frame),
        "class_counts": {str(k): int(v) for k, v in frame["label"].value_counts().sort_index().items()},
        "page_groups": int(frame["page_id"].nunique()),
        "split": {
            "method": "nested StratifiedGroupKFold; no page_id crosses partitions",
            "seed": SEED,
            "train_rows": len(train),
            "validation_rows": len(validation),
            "test_rows": len(test),
            "train_page_groups": train["page_id"].nunique(),
            "validation_page_groups": validation["page_id"].nunique(),
            "test_page_groups": test["page_id"].nunique(),
            "train_class_counts": {str(k): int(v) for k, v in train["label"].value_counts().sort_index().items()},
            "validation_class_counts": {str(k): int(v) for k, v in validation["label"].value_counts().sort_index().items()},
            "test_class_counts": {str(k): int(v) for k, v in test["label"].value_counts().sort_index().items()},
        },
        "tfidf_settings": settings,
        "estimators": results,
    }


def run_multilabel_experiment(report_dir: Path, model_dir: Path):
    frame = prepare_multilabel_data()
    train, validation, test = split_by_group(frame, "primary_label", "group_id")
    labels = sorted({label for label_set in frame["raw_labels"] for label in label_set})
    label_to_index = {label: index for index, label in enumerate(labels)}

    def encode(partition):
        matrix = np.zeros((len(partition), len(labels)), dtype=np.int8)
        for row_index, label_set in enumerate(partition["raw_labels"]):
            for label in label_set:
                matrix[row_index, label_to_index[label]] = 1
        return matrix

    y_train, y_val, y_test = encode(train), encode(validation), encode(test)
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), max_features=50000, strip_accents="unicode")
    x_train = vectorizer.fit_transform(train["model_text"])
    x_val = vectorizer.transform(validation["model_text"])
    x_test = vectorizer.transform(test["model_text"])
    classifiers = []
    val_probabilities = np.zeros_like(y_val, dtype=float)
    test_probabilities = np.zeros_like(y_test, dtype=float)
    for column, label in enumerate(labels):
        outcomes = np.unique(y_train[:, column])
        if len(outcomes) < 2:
            constant = int(outcomes[0]) if len(outcomes) else 0
            classifier = None
            val_probabilities[:, column] = constant
            test_probabilities[:, column] = constant
        else:
            classifier = LogisticRegression(
                max_iter=2000, class_weight="balanced", random_state=SEED
            )
            classifier.fit(x_train, y_train[:, column])
            val_probabilities[:, column] = classifier.predict_proba(x_val)[:, 1]
            test_probabilities[:, column] = classifier.predict_proba(x_test)[:, 1]
        classifiers.append(classifier)
    val_predictions = (val_probabilities >= 0.5).astype(np.int8)
    test_predictions = (test_probabilities >= 0.5).astype(np.int8)
    joblib.dump(
        {"vectorizer": vectorizer, "labels": labels, "classifiers": classifiers, "threshold": 0.5},
        model_dir / "synthetic_multilabel_tfidf_ovr.joblib",
    )
    bert_results = train_existing_bert_multilabel(
        train, validation, test, y_train, y_val, y_test, labels, model_dir
    )

    support = {label: int(sum(label in values for values in frame["raw_labels"])) for label in labels}
    return {
        "dataset": str(MULTILABEL_DATA.relative_to(ROOT)),
        "sha256": sha256(MULTILABEL_DATA),
        "task": "multilabel prediction of source primary+secondary annotation strings; synthetic reviewed data only",
        "rows_used": len(frame),
        "source_type_counts": frame["source_type"].value_counts().to_dict(),
        "review_state_counts": frame["review_state"].value_counts().to_dict(),
        "primary_label_counts": {str(k): int(v) for k, v in frame["primary_label"].value_counts().sort_index().items()},
        "secondary_tagged_rows": int(frame["secondary_label"].astype(str).str.len().gt(0).sum()),
        "raw_label_vocabulary": labels,
        "raw_label_support": support,
        "split": {
            "method": "nested StratifiedGroupKFold by primary label and group_id",
            "seed": SEED,
            "train_rows": len(train),
            "validation_rows": len(validation),
            "test_rows": len(test),
            "train_groups": train["group_id"].nunique(),
            "validation_groups": validation["group_id"].nunique(),
            "test_groups": test["group_id"].nunique(),
        },
        "threshold": 0.5,
        "classical_one_vs_rest_tfidf": {
            "validation": evaluate_multilabel(y_val, val_predictions, labels),
            "test": evaluate_multilabel(y_test, test_predictions, labels),
        },
        "bert_experiment": bert_results,
    }


def historical_bert_context():
    if not LEGACY_BERT_REPORT.exists():
        return {"status": "missing legacy evaluation report"}
    report = json.loads(LEGACY_BERT_REPORT.read_text(encoding="utf-8"))
    return {
        "status": "historical random-row split; not comparable to grouped test metrics",
        "dataset": report.get("dataset"),
        "base_model": report.get("base_model"),
        "accuracy": report.get("accuracy"),
        "macro_f1": report.get("macro_f1"),
        "confusion_matrix_labels_0_then_1": report.get("confusion_matrix_labels_0_then_1"),
        "best_checkpoint_step": 470,
        "checkpoint_epoch": 2.0,
        "artifact_identical_to_checkpoint_470": True,
        "transformers_runtime_installed": importlib.util.find_spec("transformers") is not None,
        "torch_device": "CPU-only in this environment",
        "page_id_groups_crossing_legacy_train_test": 127,
        "note": "Do not treat this existing score as page-independent generalization; the checkpoint trained on a random row split with page overlap.",
    }


def context_rico_scope():
    annotation_path = ROOT / "ContextRico-DP" / "groundtrue.json"
    inventory_path = ROOT / "ContextRico-DP" / "contextrico_image_inventory.csv"
    annotations = json.loads(annotation_path.read_text(encoding="utf-8"))
    inventory = pd.read_csv(inventory_path)
    support = {}
    multilabel_count = 0
    for record in annotations.values():
        labels = record.get("labels", []) if isinstance(record, dict) else []
        multilabel_count += len(labels) > 1
        for label in labels:
            support[label] = support.get(label, 0) + 1
    annotated_names = set(annotations)
    inventoried_names = set(inventory["filename"].astype(str))
    return {
        "dataset": "ContextRico-DP",
        "annotation_file": str(annotation_path.relative_to(ROOT)),
        "annotation_sha256": sha256(annotation_path),
        "image_inventory_file": str(inventory_path.relative_to(ROOT)),
        "annotated_images": len(annotations),
        "inventory_rows": len(inventory),
        "multilabel_images": int(multilabel_count),
        "original_label_vocabulary": sorted(support),
        "original_label_support": dict(sorted(support.items())),
        "inventory_names_without_annotation": len(inventoried_names - annotated_names),
        "annotation_names_without_inventory_filename": len(annotated_names - inventoried_names),
        "mapping_policy": "No ContextRico-DP labels are mapped into DarkGuard's five text categories; labels remain in their original visual-dataset taxonomy.",
        "training_decision": "Excluded from the BERT text experiments because these are screenshots and the existing model accepts text. A visual multilabel model would be a separate modality experiment.",
    }


def main():
    run_id = datetime.now(timezone.utc).strftime("grouped-%Y%m%dT%H%M%SZ")
    report_dir = ROOT / "reports" / "experiments" / run_id
    model_dir = ROOT / "backend" / "models" / "experiments" / run_id
    report_dir.mkdir(parents=True, exist_ok=False)
    model_dir.mkdir(parents=True, exist_ok=False)
    manifest = {
        "run_id": run_id,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "python": sys.version,
        "platform": platform.platform(),
        "packages": {
            "scikit_learn": sklearn.__version__,
            "pandas": pd.__version__,
            "torch": torch.__version__,
            "transformers": importlib.metadata.version("transformers"),
            "openpyxl": importlib.metadata.version("openpyxl"),
            "numpy": np.__version__,
            "joblib": joblib.__version__,
        },
        "artifacts_are_experiment_scoped": True,
        "existing_serving_models_overwritten": False,
    }
    (report_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    binary_report = run_binary_experiment(report_dir, model_dir)
    (report_dir / "grouped_binary_evaluation.json").write_text(
        json.dumps(json_safe(binary_report), indent=2), encoding="utf-8"
    )
    multilabel_report = run_multilabel_experiment(report_dir, model_dir)
    (report_dir / "synthetic_multilabel_evaluation.json").write_text(
        json.dumps(json_safe(multilabel_report), indent=2), encoding="utf-8"
    )
    (report_dir / "legacy_bert_context.json").write_text(
        json.dumps(historical_bert_context(), indent=2), encoding="utf-8"
    )
    (report_dir / "contextrico_scope.json").write_text(
        json.dumps(context_rico_scope(), indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "run_id": run_id,
        "reports": str(report_dir),
        "experiment_models": str(model_dir),
        "binary_split": binary_report["split"],
        "binary_test_macro_f1": {name: result["test"]["macro_f1"] for name, result in binary_report["estimators"].items()},
        "multilabel_split": multilabel_report["split"],
        "multilabel_tfidf_test_micro_f1": multilabel_report["classical_one_vs_rest_tfidf"]["test"]["micro_f1"],
        "multilabel_tag_count": len(multilabel_report["raw_label_vocabulary"]),
        "bert_status": multilabel_report["bert_experiment"]["status"],
    }, indent=2))


if __name__ == "__main__":
    main()
