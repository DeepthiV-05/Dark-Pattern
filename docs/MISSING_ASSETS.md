# Missing assets and dataset status

The workspace includes `data/raw/dataset.tsv` and a `ContextRico-DP/` image archive with `groundtrue.json`, image inventory, label corrections, and feature descriptions. ContextRico-DP has multilabel image annotations, but its 19 original labels are not the text API's five categories. Keep those labels unchanged and do not train the existing text BERT on screenshots. A visual model would be a separate modality experiment requiring its own evaluation and mapping review.
