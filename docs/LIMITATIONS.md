# Limitations

- Rule matches indicate potential concerns, not verified deception.
- Rule confidence values are heuristic and are not calibrated probabilities.
- The current extension extracts text/DOM context but does not implement OCR or a visual classifier.
- The ML baseline predicts the source dataset's binary label and is not yet integrated as a five-category detector.
- Hidden-cost detection needs actual checkout/price comparison context; keyword detection alone is insufficient.
- The extension/backend integration must be manually verified in Chrome before claiming browser-level success.
- The current ML split is random and should be replaced with a grouped split if page-level leakage is present.
