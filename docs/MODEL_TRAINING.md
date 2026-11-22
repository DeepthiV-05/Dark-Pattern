# Model training

From the repository root:

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
python scripts/audit_dataset.py
python backend/ml/train.py
```

The baseline uses TF-IDF word unigrams/bigrams plus Logistic Regression to predict the dataset's original binary `label` column. It writes `backend/models/text_baseline.joblib` and `reports/baseline_evaluation.json`.

Important research caveat: this script uses a stratified random split. If records from the same page or near-duplicate page content appear across the split, final research evaluation should use a grouped/page-aware split. Treat the first metrics as baseline diagnostics, not final generalization claims.

## Reproducible grouped experiment

The research runner compares TF-IDF Logistic Regression, Linear SVM, and Multinomial Naive Bayes on the binary `data/raw/dataset.tsv` task using page-ID-grouped train/validation/test folds. It also evaluates the reviewed rows in `darkguard_development.xlsx` as a separate multilabel task, preserving the workbook's primary and secondary label strings.

Install optional training dependencies and run:

```bash
python -m pip install -r backend/requirements-training.txt
python backend/ml/research_experiment.py
```

Each run writes a unique directory under `reports/experiments/` and `backend/models/experiments/`; it does not overwrite the serving model or legacy reports. The multilabel BERT experiment initializes from the local BERT encoder, replaces only its experiment-specific output head, and is not connected to the API. ContextRico-DP is an image dataset with its own multilabel taxonomy and is not mapped to the text model's five categories.
