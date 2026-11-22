# DarkGuard AI grouped training experiment

Run ID: `grouped-20261104T065122Z`  
Seed: 42  
The experiment artifacts are isolated under this report folder and the matching `backend/models/experiments/` folder. Existing serving models and legacy evaluation reports were not overwritten.

## Existing implementation assessment

- The serving model is `BertForSequenceClassification` initialized from `bert-base-uncased`, with a **single-label, two-output binary head**. It accepts the API's element text plus context, tokenized to 192 tokens. `TextModel.predict()` returns a binary label and confidence. The API's five-category findings are still created by the rule engine; the model only adds `bert_classifier` as a supporting source when a rule already matched.
- The current TF-IDF baseline is word unigram/bigram TF-IDF plus balanced Logistic Regression.
- The saved `bert_darkguard` weights are identical to `bert_checkpoints/checkpoint-470`; the checkpoint state records epoch 2 and best macro-F1 0.9702. The old report evaluates a random row split, not a page-group split.
- `data/raw/dataset.tsv` has 2,360 raw rows and 2,349 cleaned rows, balanced binary labels, and 1,248 unique page IDs after cleaning. The prior random split put rows from **127 page IDs** in both train and test. Its scores are not page-independent generalization estimates.
- The original TSV `Pattern Category` taxonomy is single-label per row and is not the same as DarkGuard's five target categories.

## Binary task: original TSV labels

The grouped split uses `StratifiedGroupKFold`, seed 42, and holds out whole `page_id` groups: 1,502 train rows / 798 groups, 376 validation rows / 199 groups, 471 test rows / 251 groups. Test support is 235 label-0 and 236 label-1 rows. There is no page-ID overlap among partitions.

| Model | Accuracy | Balanced accuracy | Macro-F1 | Confusion matrix (true labels 0,1; predicted columns 0,1) |
|---|---:|---:|---:|---|
| TF-IDF + Logistic Regression | 0.9384 | 0.9385 | **0.9384** | `[[223, 12], [17, 219]]` |
| TF-IDF + Linear SVM | 0.9384 | 0.9384 | 0.9384 | `[[218, 17], [12, 224]]` |
| TF-IDF + Multinomial Naive Bayes | 0.8238 | 0.8235 | 0.8196 | `[[158, 77], [6, 230]]` |

Logistic Regression and Linear SVM are effectively tied on this one grouped holdout. Logistic Regression is the conservative baseline choice because it matches the existing pipeline and provides scores that can later be calibrated; calibration was not evaluated here. Naive Bayes has substantially more false positives on this split. These are source-binary results, not five-category DarkGuard metrics.

The historical BERT result is accuracy 0.9702 / macro-F1 0.9702 with confusion matrix `[[229, 5], [9, 227]]`, but it uses the random row split and 127 page IDs cross its train/test boundary. It is **not directly comparable** to the grouped results. I did not resume that binary checkpoint against a grouped test set because its weights have already seen data from overlapping page groups.

## Multilabel task: reviewed synthetic workbook

`darkguard_development.xlsx` has 999 spreadsheet rows, of which 480 are nonempty, reviewed, accepted synthetic examples. Its eight primary labels have 60 examples each. There are 258 nonempty secondary-tag annotations; primary plus secondary values form a 64-string raw label vocabulary. The grouped split is 305 train rows / 84 groups, 76 validation / 20 groups, and 99 test / 27 groups, stratified by primary label. Original label strings were kept as separate outputs; case and spelling variants were not silently merged. This task does not map those tags to DarkGuard's five production categories.

| Model | Test micro-F1 | Test macro-F1 (all 64 labels) | Macro-F1 (labels present in test) | Weighted-F1 | Hamming loss | Subset accuracy |
|---|---:|---:|---:|---:|---:|---:|
| TF-IDF one-vs-rest Logistic Regression | 0.4632 | 0.1535 | 0.3508 | **0.7126** | 0.04025 | 0.0404 |
| Existing BERT encoder + experimental 64-output multilabel head | **0.6910** | 0.1123 | 0.2568 | 0.6363 | **0.01468** | **0.2929** |

The BERT experiment initialized from the local binary BERT encoder, replaced only the experiment's output head, and fine-tuned with multilabel BCE loss for three CPU epochs (best validation micro-F1 at epoch 3; threshold 0.5). Its artifact is separate from the two-class serving model and is not connected to the API. BERT does better on micro-F1, Hamming loss, and exact-set accuracy, while TF-IDF does better on macro and weighted F1. The low macro scores reflect the sparse long-tail tags; many tags have only one to a few examples and several have no test support.

Selected primary-label test confusion counts (support / TP / FP / FN / F1):

| Raw primary label | Support | TP | FP | FN | F1 |
|---|---:|---:|---:|---:|---:|
| `FAKE_URGENCY` | 18 | 18 | 23 | 0 | 0.610 |
| `SCARCITY` | 11 | 11 | 0 | 0 | 1.000 |
| `MISLEADING_CTA` | 14 | 12 | 6 | 2 | 0.750 |
| `COUNTDOWN_TIMER` | 12 | 12 | 0 | 0 | 1.000 |
| `HIDDEN_COSTS` | 21 | 14 | 0 | 7 | 0.800 |
| `FORCED_CONTINUITY` | 12 | 12 | 0 | 0 | 1.000 |
| `CONFIRMSHAMING` | 12 | 12 | 0 | 0 | 1.000 |
| `NO_DARK_PATTERN` | 13 | 9 | 12 | 4 | 0.529 |

These are **synthetic-set measurements only**, not real-world performance. The workbook also has 120 `reviewer_label` values that differ from `label` after simple case/separator normalization, largely due to aliases such as `NO_DARK_PATTERN` versus “Not a dark pattern” and `CONFIRMSHAMING` versus `Confirm_Shamming`. The experiment used the workbook's `label`/`secondary_label` fields, retained original strings, and did not treat `reviewer_label` as an override.

## ContextRico-DP scope and mapping limits

`ContextRico-DP/groundtrue.json` labels 1,608 images with 19 original categories; 328 images have multiple labels. Its image inventory has 1,609 entries (3 inventory filenames without annotation and 2 annotation filenames without an inventory match). This is visual data, not input for the existing text BERT. No ContextRico label was mapped into the five DarkGuard text categories. A screenshot model would be a separate visual experiment, not a continuation of this text-model evaluation.

## Recommendation

Keep the current rule engine and serving BERT behavior unchanged. For the binary source task, retain TF-IDF Logistic Regression as the practical classical baseline and Linear SVM as a nearly tied comparator; do not promote the old 0.9702 BERT score as a page-independent benchmark. The multilabel BERT result is promising on the synthetic workbook's aggregate metrics but is not ready to replace anything: the sparse label tail, synthetic-only source, and primary-label errors require more reviewed, naturally occurring examples and a label-alias audit before production use.
