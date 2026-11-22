# DarkGuard AI

DarkGuard AI is a local-first Chrome extension and FastAPI service that flags potentially suspicious e-commerce design signals and provides evidence-based explanations. It is a research prototype, not a tool that can prove intent or deception from text alone.

## What is included

- Chrome Manifest V3 extension with popup, visible text/DOM extraction, and a scan action.
- FastAPI endpoints: `/health`, `/analyze`, `/categories`, `/model-info`.
- Contextual rules for urgency, scarcity, fee language, confirmshaming, and absolute promotional claims.
- TF-IDF + Logistic Regression training script for the source dataset's binary `label` column.
- Dataset audit, baseline evaluation, and API/rule tests.
- Architecture, privacy, limitations, dataset mapping, and setup documentation.

## 1. Install dependencies

Python 3.10+ recommended (Python 3.11 recommended).

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2. Audit and train the baseline

```bash
python scripts/audit_dataset.py
python backend/ml/train.py
```

This trains a binary model using the original `label` column. It does **not** train a five-category detector. See `docs/DATASET_LABEL_MAPPING.md` and `docs/LIMITATIONS.md`.

## 3. Start the backend

From the project root:

```bash
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8001
```

Open `http://127.0.0.1:8001/health` or `http://127.0.0.1:8001/docs`.

The unpacked development extension shows a **Developer scan diagnostics** section with count-only scan metrics. To emit numeric scan summaries from the API as well, start it with `DARKGUARD_DIAGNOSTICS=1`. Page text and form values are never written to diagnostic logs.

## 4. Load the extension in Chrome

1. Open `chrome://extensions`.
2. Enable Developer mode.
3. Click **Load unpacked**.
4. Select this project's `extension/` folder.
5. Open a regular HTTP/HTTPS shopping page.
6. Click the DarkGuard AI extension icon, then **Scan current page**.

The backend must be running locally. If the content script does not appear on an already-open page, reload that page and scan again. Chrome restricted pages cannot be scanned.

## 5. Run tests

```bash
PYTHONPATH=backend pytest backend/tests -q
```

## 6. Docker (optional)

```bash
docker compose up --build
```

If you want the trained model inside Docker, train it first. The model is intentionally not committed to source control.

## Research limitations

- Text patterns are signals, not proof of false claims.
- Rule confidence is heuristic, not calibrated probability.
- The ML baseline uses the source dataset's binary label and is not yet mapped to the five target categories.
- Visual/OCR analysis is not implemented in this initial milestone because suitable annotations are not available in the current project assets.
- Browser-level behavior should be manually verified in Chrome before a demo or research claim.
