import json

from app import main
from fastapi.testclient import TestClient


CONTROLLED_CASES = {
    "fake_urgency": {
        "positive": [
            "Limited-time offer: save today",
            "Hurry up and order today",
            "Act now before this deal ends",
            "Offer expires in 2 hours",
            "Order within 15 minutes to get free delivery",
        ],
        "negative": [
            "Offer details are shown on the product page",
            "Sale price is shown at checkout",
            "Delivery takes about 2 hours",
            "You can order whenever you like",
            "Limited sizes are available in several colors",
        ],
    },
    "false_scarcity": {
        "positive": [
            "Only 4 items left",
            "Only 2 in stock",
            "Only a few left",
            "This item is selling fast",
            "Limited stock available",
        ],
        "negative": [
            "4 items are in your cart",
            "Available in three sizes",
            "Check availability for your location",
            "Stock information is updated daily",
            "Several color options are available",
        ],
    },
    "hidden_costs": {
        "positive": [
            "An additional service fee applies at checkout",
            "Delivery charge added at checkout",
            "Shipping is not included in the displayed price",
            "Tax will be added later",
            "Processing fee is charged during checkout",
        ],
        "negative": [
            "Delivery is included in the listed price",
            "Taxes are included in the total",
            "Shipping is free",
            "Service charge waived for this order",
            "The total price includes delivery",
        ],
    },
    "confirmshaming": {
        "positive": [
            "No thanks, I don't want to save money",
            "No, I love paying full price",
            "No thanks, I prefer paying full price",
            "I prefer to pay more",
            "I don't care about discounts",
        ],
        "negative": [
            "No thanks",
            "I prefer not to subscribe",
            "Continue without email updates",
            "Decline discount",
            "I'd rather buy later",
        ],
    },
    "misleading_information": {
        "positive": [
            "100% guaranteed results",
            "Risk-free purchase",
            "Free forever",
            "Guaranteed best price",
            "Lowest price anywhere",
        ],
        "negative": [
            "Compare prices across products",
            "Our products are popular with customers",
            "Check whether this is the lowest price",
            "The warranty lasts one year",
            "Free delivery on orders over $50",
        ],
    },
}


def test_controlled_api_rule_audit_reports_per_category_metrics(monkeypatch):
    monkeypatch.setattr(main, "DIAGNOSTICS_ENABLED", True)
    cases = []
    truth = {}
    for category, groups in CONTROLLED_CASES.items():
        for label, examples in groups.items():
            for index, phrase in enumerate(examples):
                element_id = f"{category}-{label}-{index}"
                cases.append({"element_id": element_id, "tag": "P", "text": phrase, "visible": True})
                truth[element_id] = category if label == "positive" else None

    response = TestClient(main.app).post("/analyze", json={"elements": cases})
    assert response.status_code == 200
    data = response.json()
    predicted = {}
    for finding in data["findings"]:
        predicted.setdefault(finding["element_id"], set()).add(finding["category"])

    metrics = {}
    for category, groups in CONTROLLED_CASES.items():
        tp = fp = fn = tn = 0
        for element_id, expected_category in truth.items():
            expected = expected_category == category
            actual = category in predicted.get(element_id, set())
            if expected and actual:
                tp += 1
            elif not expected and actual:
                fp += 1
            elif expected and not actual:
                fn += 1
            else:
                tn += 1
        metrics[category] = {
            "precision": tp / (tp + fp) if tp + fp else 0.0,
            "recall": tp / (tp + fn) if tp + fn else 0.0,
            "false_positives": fp,
            "false_negatives": fn,
            "true_negatives": tn,
            "true_positives": tp,
        }
        assert data["diagnostics"][f"rule_evaluations_{category}"] == len(cases)
        assert data["diagnostics"][f"rule_matches_{category}"] == tp + fp

    print("CONTROLLED_SYNTHETIC_API_METRICS=" + json.dumps(metrics, sort_keys=True))
    assert all(row["true_positives"] == 5 and row["false_negatives"] == 0 for row in metrics.values())
