
# DarkGuard AI

**AI-assisted detection of deceptive and manipulative design patterns in e-commerce websites.**

DarkGuard AI is a local-first Chrome browser extension backed by a FastAPI service that analyzes webpage content and identifies potentially manipulative design signals. It combines contextual rule-based detection with machine learning experiments to help users understand suspicious shopping-page content.

> DarkGuard AI is a research prototype. Detected patterns are indicators of potentially manipulative design and do not prove deceptive intent.

---

## Features

- **Real-time webpage scanning** — Extracts visible webpage text and relevant DOM content through a Chrome extension.
- **Contextual detection** — Identifies potential dark-pattern signals using rule-based analysis.
- **Multiple detection categories** — Examines urgency, scarcity, hidden costs, confirmshaming, and promotional claims.
- **Machine learning experiments** — Includes TF-IDF-based classifiers and BERT-based experimentation.
- **Explainable results** — Provides explanations and evidence for detected signals.
- **Local-first architecture** — Communicates with a locally running backend.
- **Developer diagnostics** — Provides count-based scan diagnostics without logging webpage content.
- **Evaluation and testing** — Includes model evaluation reports, rule benchmarks, and API tests.

---

## Architecture

```text
          ┌──────────────────────────┐
          │     Shopping Website    │
          └────────────┬─────────────┘
                       │
                       ▼
          ┌──────────────────────────┐
          │   Chrome Browser         │
          │                          │
          │ Content Script           │
          │ DOM/Text Extraction      │
          └────────────┬─────────────┘
                       │
                       ▼
          ┌──────────────────────────┐
          │   DarkGuard Extension    │
          │ Popup & Scan Interface   │
          └────────────┬─────────────┘
                       │ HTTP
                       ▼
          ┌──────────────────────────┐
          │     FastAPI Backend     │
          ├──────────────────────────┤
          │ Rule-Based Detection    │
          │ ML Classification       │
          │ Risk Scoring           │
          │ Explanation Generation  │
          └────────────┬─────────────┘
                       │
                       ▼
          ┌──────────────────────────┐
          │ Detection Results       │
          │ Signals & Explanations  │
          └──────────────────────────┘
```

---

## Detection Categories

| Category | Description |
|---|---|
| Urgency | Time pressure and countdown-related language |
| Scarcity | Limited availability and stock-related claims |
| Hidden Costs | Additional fees or cost-related signals |
| Confirmshaming | Manipulative wording used to influence user decisions |
| Promotional Claims | Strong or absolute promotional statements |

Detection is contextual and heuristic-based. A flagged phrase should be interpreted within the surrounding webpage context.

---

## Technology Stack

### Backend
- Python
- FastAPI
- Scikit-learn
- Transformers
- Pydantic

### Machine Learning
- TF-IDF
- Logistic Regression
- Linear SVM
- Multinomial Naive Bayes
- BERT experimentation

### Browser Extension
- JavaScript
- HTML
- CSS
- Chrome Extension Manifest V3

### Testing & Evaluation
- Pytest
- Classification metrics
- Confusion matrix
- Dataset auditing
- Grouped evaluation experiments

---

## Project Structure

```text
DarkGuard-AI/
│
├── backend/
│   ├── app/
│   │   ├── detection/
│   │   │   └── rules.py
│   │   ├── config.py
│   │   ├── main.py
│   │   ├── ml_model.py
│   │   ├── risk.py
│   │   └── schemas.py
│   │
│   ├── ml/
│   │   ├── train.py
│   │   ├── train_bert.py
│   │   ├── evaluate_baseline.py
│   │   └── research_experiment.py
│   │
│   ├── tests/
│   │
│   ├── models/
│   │   └── .gitkeep
│   │
│   ├── requirements.txt
│   └── requirements-training.txt
│
├── extension/
│   ├── background/
│   │   └── service-worker.js
│   ├── content/
│   │   └── content.js
│   ├── popup/
│   │   ├── popup.html
│   │   ├── popup.css
│   │   └── popup.js
│   └── tests/
│
├── docs/
│   ├── API.md
│   ├── ARCHITECTURE.md
│   ├── EVALUATION.md
│   ├── LIMITATIONS.md
│   ├── MODEL_TRAINING.md
│   ├── PRIVACY.md
│   └── TESTING.md
│
├── reports/
│   └── evaluation reports
│
├── scripts/
│   └── audit_dataset.py
│
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

---
## 📊 Dataset Information

DarkGuard AI uses multiple datasets for dark-pattern detection, combining publicly available datasets with synthetic data.

### Datasets Used

| Dataset | Source | Purpose |
|---|---|---|
| EC DarkPattern | [GitHub](https://github.com/yamanalab/ec-darkpattern) | Text-based dark-pattern detection and classification |
| ContextRico-DP | [Zenodo](https://zenodo.org/records/15036779) | Exploration of contextual and visual dark patterns |
| Deceptive UX: Synthetic Dataset for Dark Pattern Classification | [IEEE DataPort](https://ieee-dataport.org/documents/deceptive-ux-synthetic-dataset-dark-pattern-classification) | Synthetic data for dark-pattern classification and model experimentation |

### Dataset Processing

The textual data used for model development underwent preprocessing, including:

- Data cleaning
- Duplicate removal
- Text normalization
- Label preparation
- TF-IDF feature extraction

### Dataset Usage

These datasets supported experimentation with:

- Logistic Regression
- Linear Support Vector Machine (SVM)
- Multinomial Naive Bayes
- BERT-based text classification

ContextRico-DP was explored for contextual and visual dark-pattern analysis but was not integrated into the implemented text-classification pipeline.

### Dataset Availability

The datasets are not stored in this repository. Refer to the original sources linked above for access and licensing information.

Dataset files and trained model artifacts are excluded from version control to keep the repository lightweight.
## Installation

### Prerequisites

- Python 3.10+
- Google Chrome
- Git

### 1. Clone the repository

```bash
git clone https://github.com/prii13/Dark-Pattern.git
cd Dark-Pattern
```

### 2. Create a virtual environment

**Windows:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux/macOS:**

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

For model training and experimentation:

```bash
pip install -r backend/requirements-training.txt
```

---

## Running the Backend

From the repository root:

```bash
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8001
```

### Backend endpoints

| Endpoint | Description |
|---|---|
| `/health` | Health check |
| `/analyze` | Analyze extracted webpage content |
| `/categories` | Available detection categories |
| `/model-info` | Model information |

API documentation:

- http://127.0.0.1:8001/docs

Health endpoint:

- http://127.0.0.1:8001/health

---

## Installing the Chrome Extension

1. Start the DarkGuard AI backend.
2. Open Chrome.
3. Navigate to `chrome://extensions`.
4. Enable **Developer mode**.
5. Click **Load unpacked**.
6. Select the `extension` folder from the repository.
7. Open an e-commerce website.
8. Click the DarkGuard AI extension icon.
9. Select **Scan current page**.

If the extension is loaded while a webpage is already open, reload the webpage before scanning.

Chrome-restricted pages cannot be scanned.

---

## Model Training

The repository contains scripts for dataset auditing, baseline training, and model experimentation.

### Audit the dataset

```bash
python scripts/audit_dataset.py
```

### Train the baseline model

```bash
python backend/ml/train.py
```

### Model experiments

Additional scripts are available under:

```text
backend/ml/
```

The baseline model uses the source dataset's binary labels. It is not equivalent to a fully trained five-category dark-pattern classifier.

Datasets and trained model artifacts are intentionally excluded from this repository.

---

## Testing

Run the backend tests:

```bash
PYTHONPATH=backend pytest backend/tests -q
```

The test suite covers API behavior, detection rules, extension configuration, and controlled rule evaluation.

---

## Evaluation

DarkGuard AI includes evaluation artifacts and experiments for analyzing its detection performance.

Evaluation includes:

- Accuracy
- Precision
- Recall
- F1-score
- ROC-AUC
- PR-AUC
- Confusion matrix analysis
- Grouped evaluation experiments

Refer to the `reports/` directory and `docs/EVALUATION.md` for detailed results and methodology.

Results should be interpreted according to the dataset, evaluation split, and experimental setup. Random splits may overestimate generalization when samples from the same webpage appear across different partitions.

---

## Privacy

DarkGuard AI is designed around local processing.

- Webpage content is processed through the local backend.
- Diagnostic logging is designed to avoid recording webpage text or form values.
- The project does not require a centralized user-content collection server.

See [`docs/PRIVACY.md`](docs/PRIVACY.md) for more details.

---

## Limitations

- Text-based detection cannot prove that a website intends to deceive users.
- Rule-based confidence scores are heuristic and are not calibrated probabilities.
- The baseline ML model operates on binary labels rather than the five detection categories.
- Visual dark-pattern detection using computer vision and OCR is not implemented in the current milestone.
- Website structure and dynamically rendered content may affect extraction.
- Browser-level behavior should be tested manually before making deployment or research claims.

See [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md).

---

## Future Work

- Visual dark-pattern detection using computer vision and OCR
- Multimodal text and DOM analysis
- Improved context-aware classification
- Multilingual dark-pattern detection
- Expanded browser compatibility
- Better explainability and evidence visualization
- Model optimization for efficient local inference

---

## Disclaimer

DarkGuard AI is an academic research prototype intended to improve awareness of potentially manipulative interface design.

A detection result should not be treated as definitive proof that a website is deceptive, fraudulent, or malicious.

---

## Authors

**Mohana Priya M, Deepthi V, Harisha F**

M.Tech Artificial Intelligence  
Research Project — 2026
