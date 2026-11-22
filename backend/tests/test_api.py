import pytest
import json
from starlette.requests import Request
from pydantic import ValidationError

from app.main import analyze, categories, health
from app.schemas import AnalyzeRequest
from app.main import sanitized_validation_error
from fastapi.exceptions import RequestValidationError


def test_health():
    assert health()["status"] == "ok"


def test_categories():
    data = categories()
    assert len(data["categories"]) == 5


def test_detects_scarcity_as_potential_not_proof():
    response = analyze(AnalyzeRequest.model_validate({
        "page_url": "https://shop.example/item",
        "page_title": "Item",
        "elements": [{"element_id": "x", "tag": "P", "text": "Only 2 items left!", "context": "Limited stock"}],
    }))
    data = response.model_dump()
    assert data["summary"]["total_findings"] >= 1
    finding = next(f for f in data["findings"] if f["category"] == "false_scarcity")
    assert finding["status"] == "potential_concern"
    assert "not been independently verified" in finding["explanation"]


def test_empty_page_has_no_findings():
    response = analyze(AnalyzeRequest.model_validate({"page_url": "https://shop.example", "elements": []}))
    assert response.findings == []


def test_hidden_elements_ignored():
    response = analyze(AnalyzeRequest.model_validate({"elements": [{"text": "Only 2 items left", "visible": False}]}))
    assert response.findings == []


def test_diagnostics_count_flow():
    response = analyze(AnalyzeRequest.model_validate({
        "diagnostics": {"dom_elements_examined": 10, "elements_sent_to_backend": 1},
        "elements": [{"text": "An extra fee is added at checkout", "visible": True}],
    }))
    diagnostics = response.diagnostics
    assert diagnostics["elements_received_by_backend"] == 1
    assert diagnostics["elements_processed_by_rule_engine"] == 1
    assert diagnostics["rules_evaluated"] == 5
    assert diagnostics["rule_matches"] == diagnostics["findings_returned"] == 1


def test_duplicate_descendant_context_does_not_duplicate_findings():
    response = analyze(AnalyzeRequest.model_validate({
        "elements": [
            {"element_id": "child-a", "text": "Only 2", "context": "Only 2 items left · Choose a size"},
            {"element_id": "child-b", "text": "items left", "context": "Only 2 items left · Choose a size"},
        ],
    }))
    assert len([finding for finding in response.findings if finding.category == "false_scarcity"]) == 1


def test_oversized_element_is_rejected_by_request_validation():
    with pytest.raises(ValidationError):
        AnalyzeRequest.model_validate({"elements": [{"text": "x" * 2001}]})


def test_validation_response_does_not_echo_oversized_page_text():
    secret = "PRIVATE_PAGE_COPY" * 200
    try:
        AnalyzeRequest.model_validate({"elements": [{"text": secret}]})
    except ValidationError as error:
        validation_error = RequestValidationError(error.errors())
    else:
        pytest.fail("oversized request should fail validation")
    request = Request({"type": "http", "method": "POST", "path": "/analyze", "headers": []})

    response = sanitized_validation_error(request, validation_error)
    body = json.loads(response.body)
    assert response.status_code == 422
    assert body["detail"][0]["path"] == "elements.0.text"
    assert "string_too_long" == body["detail"][0]["type"]
    assert secret not in response.body.decode()
