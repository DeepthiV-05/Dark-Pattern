from app.detection.rules import evaluate_element

def test_urgency_phrase_is_signal_not_proof():
    findings=evaluate_element({"text":"Limited time offer - ends soon","visible":True})
    assert any(f["category"]=="fake_urgency" for f in findings)
    f=next(f for f in findings if f["category"]=="fake_urgency")
    assert "does not establish" in f["explanation"]

def test_normal_text_not_flagged():
    assert evaluate_element({"text":"Cotton pillowcase, machine washable","visible":True}) == []

def test_confirmshaming():
    findings=evaluate_element({"text":"No thanks, I don't want to save money","visible":True})
    assert any(f["category"]=="confirmshaming" for f in findings)

def test_confirmshaming_prefer_paying_full_price():
    findings = evaluate_element({"text": "No thanks, I prefer paying full price", "visible": True})
    assert any(f["category"] == "confirmshaming" for f in findings)

def test_neutral_opt_out_remains_unflagged():
    for text in ("No thanks", "I prefer not to subscribe", "Continue without email updates"):
        findings = evaluate_element({"text": text, "context": "Continue shopping", "visible": True})
        assert not any(f["category"] == "confirmshaming" for f in findings), text


def test_numeric_stock_claim_detected():
    findings=evaluate_element({"text":"Only 2 items left!","visible":True})
    assert any(f["category"]=="false_scarcity" for f in findings)


def test_common_storefront_variants_detected():
    samples = [
        ("Order within 12 minutes to get it tomorrow", "fake_urgency"),
        ("Only 3 in stock", "false_scarcity"),
        ("An additional delivery fee is added at checkout", "hidden_costs"),
        ("Best price guaranteed", "misleading_information"),
    ]
    for text, category in samples:
        findings = evaluate_element({"text": text, "visible": True})
        assert any(f["category"] == category for f in findings), text
