try:
    # Check before importing torch: it is a large optional dependency, and the
    # rules API should start quickly when the BERT runtime is not installed.
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    import torch
except ImportError:
    # The detector is usable in rules-only mode without optional BERT packages.
    torch = None
    AutoTokenizer = AutoModelForSequenceClassification = None
from .config import BERT_MODEL_DIR


class TextModel:
    def __init__(self):
        self.tokenizer = None
        self.model = None
        self.version = "rules-only"
        self.load()

    def load(self):
        if not torch or not AutoTokenizer or not (BERT_MODEL_DIR / "config.json").exists():
            return

        try:
            self.tokenizer = AutoTokenizer.from_pretrained(
                str(BERT_MODEL_DIR),
                local_files_only=True,
            )
            self.model = AutoModelForSequenceClassification.from_pretrained(
                str(BERT_MODEL_DIR),
                local_files_only=True,
            )
            # CPU inference to reduce GPU/Metal load on the laptop.
            self.model.to("cpu")
            self.model.eval()
            self.version = "bert-darkguard-v1"
        except Exception as exc:
            print(f"BERT model could not be loaded: {exc}")
            self.tokenizer = None
            self.model = None

    @property
    def available(self):
        return self.model is not None and self.tokenizer is not None

    def predict(self, text: str) -> dict | None:
        if not self.available or not text.strip():
            return None

        try:
            inputs = self.tokenizer(
                text,
                return_tensors="pt",
                truncation=True,
                max_length=192,
            )

            with torch.inference_mode():
                outputs = self.model(**inputs)
                probabilities = torch.softmax(
                    outputs.logits, dim=-1
                )[0]

            index = int(probabilities.argmax().item())

            return {
                "label": str(index),
                "confidence": float(probabilities[index].item()),
            }
        except Exception as exc:
            print(f"BERT prediction failed: {exc}")
            return None
