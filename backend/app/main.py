
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from uuid import uuid4
import logging

from .schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    Finding,
    AnalyzeSummary,
)
from .detection.rules import evaluate_element, RULE_COUNT
from .risk import summarize_risk
from .ml_model import TextModel
from .config import MAX_ELEMENTS, MAX_TEXT_LENGTH, DIAGNOSTICS_ENABLED

logger = logging.getLogger("darkguard.scan")
if DIAGNOSTICS_ENABLED:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger().setLevel(logging.INFO)
    logger.setLevel(logging.INFO)


app = FastAPI(
    title="DarkGuard AI API",
    version="0.1.0",
    description=(
        "Evidence-aware detection of potentially deceptive "
        "e-commerce design patterns"
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    # Chrome assigns each unpacked extension an ID. Starlette's
    # allow_origins list is exact-match, so the former "chrome-extension://*"
    # entry never allowed a real extension origin.
    allow_origin_regex=r"chrome-extension://[a-p]{32}",
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RequestValidationError)
def sanitized_validation_error(request: Request, exc: RequestValidationError):
    """Return actionable validation details without echoing submitted page text."""
    detail = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", ()))
        detail.append({
            "path": location,
            "message": error.get("msg", "Invalid request value"),
            "type": error.get("type", "value_error"),
        })
    return JSONResponse(status_code=422, content={"detail": detail})

# Load the trained BERT model when the API starts.
model = TextModel()


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_available": model.available,
        "model_version": model.version,
        "api_version": app.version,
    }


@app.get("/categories")
def categories():
    return {
        "categories": [
            {"id": "fake_urgency", "name": "Fake urgency"},
            {"id": "false_scarcity", "name": "False scarcity"},
            {"id": "hidden_costs", "name": "Hidden costs"},
            {"id": "confirmshaming", "name": "Confirmshaming"},
            {
                "id": "misleading_information",
                "name": "Misleading information",
            },
        ]
    }


@app.get("/model-info")
def model_info():
    return {
        "available": model.available,
        "version": model.version,
        "approach": "BERT binary text classifier plus contextual rules",
        "limitations": [
            (
                "The binary classifier predicts the source dataset labels; "
                "it does not identify the five DarkGuard categories."
            ),
            (
                "A positive prediction does not prove that a website claim "
                "is false or deceptive."
            ),
            (
                "Rule confidence values are heuristic and are not "
                "calibrated probabilities."
            ),
        ],
    }


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    scan_id = str(uuid4())
    if len(request.elements) > MAX_ELEMENTS:
        raise HTTPException(
            status_code=413,
            detail=f"At most {MAX_ELEMENTS} elements are allowed",
        )

    findings = []
    elements_processed = 0
    rules_evaluated = 0
    rule_matches = 0
    category_rule_evaluations = {category: 0 for category in (
        "fake_urgency", "false_scarcity", "hidden_costs", "confirmshaming", "misleading_information"
    )}
    category_rule_matches = {category: 0 for category in category_rule_evaluations}
    seen_findings = set()

    for index, element in enumerate(request.elements):
        elements_processed += 1
        text = (element.text or "")[:MAX_TEXT_LENGTH]
        context = (element.context or "")[:MAX_TEXT_LENGTH]

        item = {
            "element_id": element.element_id or f"element-{index + 1}",
            "tag": element.tag,
            "text": text,
            "context": context,
            "visible": element.visible,
        }

        # Run BERT on the element text and its surrounding context.
        combined_text = f"{text} {context}".strip()
        prediction = model.predict(combined_text)

        # The rules determine the specific finding category and evidence.
        rule_results = evaluate_element(item)
        if element.visible and combined_text:
            rules_evaluated += RULE_COUNT
            for category in category_rule_evaluations:
                category_rule_evaluations[category] += 1
        rule_matches += len(rule_results)
        for rule_result in rule_results:
            category_rule_matches[rule_result["category"]] += 1

        for rule_result in rule_results:
            evidence = rule_result.get("evidence", [])
            # The extension sends text-bearing descendants with nearby parent
            # context. The same parent phrase may therefore match on several
            # siblings; collapse only identical category/evidence/context rows.
            finding_key = (
                rule_result["category"],
                evidence[0].casefold() if evidence else "",
                evidence[1].casefold() if len(evidence) > 1 else "",
            )
            if finding_key in seen_findings:
                continue
            seen_findings.add(finding_key)
            sources = list(rule_result["detection_source"])

            # Record the BERT prediction as supporting model output.
            # Do not change the rule's category or confidence based on
            # a binary prediction alone.
            if prediction is not None:
                sources.append("bert_classifier")

            finding_data = {
                **rule_result,
                "detection_source": sources,
            }

            findings.append(
                Finding(
                    finding_id=str(uuid4()),
                    element_id=item["element_id"],
                    **finding_data,
                )
            )

    risk = summarize_risk(
        [finding.model_dump() for finding in findings]
    )

    diagnostics = {
        **request.diagnostics,
        "elements_received_by_backend": len(request.elements),
        "elements_processed_by_rule_engine": elements_processed,
        "rules_evaluated": rules_evaluated,
        "rule_matches": rule_matches,
        "findings_returned": len(findings),
    }
    if DIAGNOSTICS_ENABLED:
        for category in category_rule_evaluations:
            diagnostics[f"rule_evaluations_{category}"] = category_rule_evaluations[category]
            diagnostics[f"rule_matches_{category}"] = category_rule_matches[category]
    if DIAGNOSTICS_ENABLED:
        logger.info("scan=%s diagnostics=%s", scan_id, diagnostics)

    return AnalyzeResponse(
        scan_id=scan_id,
        page_url=request.page_url,
        summary=AnalyzeSummary(
            total_findings=len(findings),
            risk_level=risk,
            model_available=model.available,
            mode=(
                "ml_and_rules"
                if model.available
                else "rules_only"
            ),
        ),
        findings=findings,
        model_version=model.version,
        diagnostics=diagnostics,
    )
