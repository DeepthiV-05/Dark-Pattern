# Architecture

```text
Chrome webpage
  -> Manifest V3 content script (visible text and DOM context)
  -> popup requests scan
  -> extension service worker
  -> local FastAPI /analyze
  -> contextual rule engine
  -> optional trained TF-IDF + Logistic Regression artifact
  -> risk summary and evidence-bearing findings
  -> popup UI
```

The current end-to-end MVP uses a transparent rule engine for the five target categories and provides a trainable binary text baseline. The binary model is not currently treated as a five-category classifier and does not independently prove a claim false. OCR and visual classification are future modules pending annotation availability and evaluation.
