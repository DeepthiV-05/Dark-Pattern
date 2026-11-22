from pathlib import Path
import json

import numpy as np
import pandas as pd
import torch
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    Trainer,
    TrainingArguments,
)
from torch.utils.data import Dataset


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "dataset.tsv"
MODEL_DIR = ROOT / "backend" / "models" / "bert_darkguard"
REPORTS = ROOT / "reports"

BASE_MODEL = "bert-base-uncased"
MAX_LENGTH = 192
EPOCHS = 3
BATCH_SIZE = 8
SEED = 42


class DarkPatternDataset(Dataset):
    def __init__(self, texts, labels, tokenizer):
        self.encodings = tokenizer(
            texts,
            truncation=True,
            padding="max_length",
            max_length=MAX_LENGTH,
        )
        self.labels = list(labels)

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, index):
        item = {
            key: torch.tensor(value[index])
            for key, value in self.encodings.items()
        }
        item["labels"] = torch.tensor(
            int(self.labels[index]), dtype=torch.long
        )
        return item


def compute_metrics(eval_prediction):
    logits, labels = eval_prediction
    predictions = np.argmax(logits, axis=-1)

    return {
        "accuracy": accuracy_score(labels, predictions),
        "macro_f1": f1_score(
            labels, predictions, average="macro", zero_division=0
        ),
    }


def main():
    if not DATA.exists():
        raise SystemExit(f"Dataset not found: {DATA}")

    df = pd.read_csv(DATA, sep="\t")

    if not {"text", "label"}.issubset(df.columns):
        raise SystemExit(
            f"Expected text and label columns; found {list(df.columns)}"
        )

    # Keep only valid binary labels and non-empty text.
    df = df.dropna(subset=["text", "label"]).copy()
    df["text"] = df["text"].astype(str).str.strip()
    df["label"] = pd.to_numeric(df["label"], errors="coerce")
    df = df.dropna(subset=["label"])
    df = df[df["label"].isin([0, 1])]
    df = df[df["text"].str.len() > 0]

    # Remove identical text with conflicting labels rather than guessing.
    conflicting = (
        df.groupby("text")["label"].nunique()
    )
    conflicting_texts = conflicting[conflicting > 1].index
    df = df[~df["text"].isin(conflicting_texts)]
    df = df.drop_duplicates(subset=["text"]).copy()
    df["label"] = df["label"].astype(int)

    if df["label"].nunique() != 2 or df["label"].value_counts().min() < 2:
        raise SystemExit(
            "Need at least two examples of each binary label after cleaning."
        )

    train_texts, test_texts, train_labels, test_labels = train_test_split(
        df["text"].tolist(),
        df["label"].tolist(),
        test_size=0.2,
        random_state=SEED,
        stratify=df["label"],
    )

    print(f"Cleaned rows: {len(df)}")
    print(f"Training rows: {len(train_texts)}")
    print(f"Test rows: {len(test_texts)}")
    print(f"Label distribution: {df['label'].value_counts().sort_index().to_dict()}")
    print(f"Loading pretrained model: {BASE_MODEL}")

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(
        BASE_MODEL,
        num_labels=2,
    )

    train_dataset = DarkPatternDataset(
        train_texts, train_labels, tokenizer
    )
    test_dataset = DarkPatternDataset(
        test_texts, test_labels, tokenizer
    )

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)

    training_args = TrainingArguments(
        output_dir=str(ROOT / "backend" / "models" / "bert_checkpoints"),
        num_train_epochs=EPOCHS,
        per_device_train_batch_size=BATCH_SIZE,
        per_device_eval_batch_size=BATCH_SIZE,
        learning_rate=2e-5,
        weight_decay=0.01,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="eval_macro_f1",
        greater_is_better=True,
        save_total_limit=1,
        logging_steps=25,
        report_to="none",
        seed=SEED,
        use_mps_device=torch.backends.mps.is_available(),
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=test_dataset,
        processing_class=tokenizer,
        compute_metrics=compute_metrics,
    )

    trainer.train()

    predictions = trainer.predict(test_dataset)
    predicted_labels = np.argmax(predictions.predictions, axis=-1)

    report = {
        "dataset": str(DATA.relative_to(ROOT)),
        "task": "binary dark-pattern text classification using source labels",
        "base_model": BASE_MODEL,
        "epochs": EPOCHS,
        "max_length": MAX_LENGTH,
        "cleaned_rows": int(len(df)),
        "train_rows": len(train_texts),
        "test_rows": len(test_texts),
        "label_distribution": {
            str(k): int(v)
            for k, v in df["label"].value_counts().sort_index().items()
        },
        "accuracy": float(
            accuracy_score(test_labels, predicted_labels)
        ),
        "macro_f1": float(
            f1_score(
                test_labels, predicted_labels,
                average="macro", zero_division=0
            )
        ),
        "classification_report": classification_report(
            test_labels,
            predicted_labels,
            labels=[0, 1],
            output_dict=True,
            zero_division=0,
        ),
        "confusion_matrix_labels_0_then_1": confusion_matrix(
            test_labels, predicted_labels, labels=[0, 1]
        ).tolist(),
        "limitations": [
            "The model predicts the dataset's binary labels, not the five DarkGuard categories.",
            "A predicted dark-pattern label does not prove a claim is false.",
            "The evaluation uses a random stratified split; related page samples may make scores optimistic.",
        ],
    }

    trainer.save_model(str(MODEL_DIR))
    tokenizer.save_pretrained(str(MODEL_DIR))

    (REPORTS / "bert_evaluation.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    print("\nEvaluation:")
    print(json.dumps({
        "accuracy": report["accuracy"],
        "macro_f1": report["macro_f1"],
        "confusion_matrix_labels_0_then_1":
            report["confusion_matrix_labels_0_then_1"],
    }, indent=2))
    print(f"\nSaved model and tokenizer: {MODEL_DIR}")
    print(f"Saved evaluation report: {REPORTS / 'bert_evaluation.json'}")


if __name__ == "__main__":
    main()