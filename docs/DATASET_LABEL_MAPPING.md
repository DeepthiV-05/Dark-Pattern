# Dataset label mapping

The source `dataset.tsv` is retained with its original columns and labels. The initial supervised baseline uses the source `label` column as a binary classification target; it does not claim to classify the five DarkGuard target categories.

| Source category | Initial treatment | Limitation |
|---|---|---|
| Not Dark Pattern | Preserved as source category; likely negative examples for the source binary task | Source annotation quality must be evaluated |
| Urgency | Preserved; candidate source class for urgency-pattern research | Does not establish that an offer deadline is fake |
| Scarcity | Preserved; candidate source class for scarcity-pattern research | Does not establish that a stock claim is false |
| Misdirection | Preserved | Do not automatically map to confirmshaming or misleading information |
| Social Proof | Preserved as auxiliary category | Not one of the five initial target categories |
| Obstruction | Preserved as auxiliary category | Not automatically mapped to another target category |
| Sneaking | Preserved as auxiliary category | Not automatically mapped to hidden costs without sample-level review |
| Forced Action | Preserved as auxiliary category | Not automatically mapped to confirmshaming |

The rule engine returns potential signals, not verified deception. A reviewed sample-level mapping is required before training a five-category target classifier.
