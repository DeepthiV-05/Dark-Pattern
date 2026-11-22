# DarkGuard baseline evaluation

**Evaluation date:** 2026-11-05  
**Task:** Binary classification using the source `label` column; this is not a five-category detector.  
**Model:** TF-IDF word unigram/bigram + LogisticRegression(class_weight=balanced)  
**Dataset:** `data\raw\dataset.tsv` — 2349 rows after cleaning; class distribution `{'0': 1171, '1': 1178}`.

**Split:** first fold of StratifiedGroupKFold(n_splits=5, shuffle=True); approximately 80:20 rows with page_id groups kept intact; seed 42; 1878 train and 471 test samples; 997 and 251 page groups; zero overlapping groups.

**Preprocessing:** stripped surrounding whitespace; TF-IDF unigrams/bigrams, min_df=1, max_features=50,000, unicode accent stripping. Vocabulary and IDF fit on train only. Logistic Regression uses `max_iter=2000`, balanced class weights, random_state=42.

**Metrics:** accuracy 0.9448; macro precision 0.9456; weighted precision 0.9456; macro recall 0.9448; weighted recall 0.9448; macro F1 0.9448; weighted F1 0.9448; ROC-AUC 0.9844; PR-AUC (average precision) 0.9871.

**Confusion matrix** (actual rows, predicted columns; classes 0, 1): `[[227, 8], [18, 218]]`. Per-class and average metrics are in `classification_report.txt`.

## Limitations

- The result is a binary source-label baseline, not a five-category detector.
- Page IDs are group-isolated, but the dataset has no explicit domain field to verify domain-level separation.
- This is an evaluation on the available dataset and does not establish real-world performance or prove deceptive intent.
