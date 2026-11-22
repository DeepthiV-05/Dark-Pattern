from pathlib import Path
import os

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = Path(os.getenv("DARKGUARD_MODEL_DIR", PROJECT_ROOT / "backend" / "models"))
MODEL_PATH = MODEL_DIR / "text_baseline.joblib"
BERT_MODEL_DIR = MODEL_DIR / "bert_darkguard"

MAX_ELEMENTS = int(os.getenv("DARKGUARD_MAX_ELEMENTS", "300"))
MAX_TEXT_LENGTH = int(os.getenv("DARKGUARD_MAX_TEXT_LENGTH", "2000"))
DIAGNOSTICS_ENABLED = os.getenv("DARKGUARD_DIAGNOSTICS", "0").lower() in {"1", "true", "yes", "on"}
