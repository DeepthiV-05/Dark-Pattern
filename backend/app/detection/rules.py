import re
from typing import Any


# These rules identify language that may warrant a closer look. They cannot
# determine whether a deadline, inventory count, fee, or promotional claim is
# truthful. Keep patterns tied to pressure or late disclosure wording.
PATTERNS = {
    "fake_urgency": {
        "regex": re.compile(
            r"\b(limited[- ]time(?: offer)?|hurry(?: up)?|act now|last chance|"
            r"countdown|offer expires?(?: in)?|only \d+ (?:minutes?|hours?) left|"
            r"\d+ (?:minutes?|hours?) left to (?:claim|buy|order)|"
            r"order within \d+|while (?:the )?offer lasts?)\b",
            re.I,
        ),
        "explanation": "The wording applies time pressure. The text alone does not establish that the deadline is false.",
        "harm": "Time pressure may encourage a rushed purchase decision.",
        "recommendation": "Check the offer terms and deadline before deciding.",
    },
    "false_scarcity": {
        "regex": re.compile(
            r"\b(only\s+\d+\s+(?:(?:items?|pieces?|units?|seats?)\s+)?"
            r"(?:left|remaining)|only\s+\d+\s+in stock|only a few left|"
            r"selling fast|almost sold out|limited stock|few left|stock running low)\b",
            re.I,
        ),
        "explanation": "The wording creates a scarcity impression. Actual inventory has not been independently verified.",
        "harm": "A scarcity message may pressure shoppers to buy quickly.",
        "recommendation": "Treat the stock statement as unverified unless supported by reliable inventory information.",
    },
    "hidden_costs": {
        "regex": re.compile(
            r"\b(?:extra|additional|mandatory|unexpected|unlisted)\s+"
            r"(?:service |handling |convenience |shipping |delivery |processing )?fee\b|"
            r"\b(?:fee|charge|shipping|delivery|tax(?:es)?|dut(?:y|ies))\b.{0,80}"
            r"\b(?:added|charged|calculated|revealed|shown|disclosed)\s+"
            r"(?:only\s+)?(?:at|during)\s+(?:the\s+)?checkout\b|"
            r"\b(?:not included|excluded)\s+(?:in|from)\s+(?:the\s+)?"
            r"(?:displayed|advertised|listed)?\s*(?:price|total)\b|"
            r"\b(?:fee|charge|tax(?:es)?|dut(?:y|ies))\b.{0,60}"
            r"\b(?:added later|on top of|in addition)\b",
            re.I,
        ),
        "explanation": "The wording may indicate that a cost is added or disclosed late. Review the full price breakdown; this text alone does not prove a hidden fee.",
        "harm": "A late or unclear fee can change the total purchase cost.",
        "recommendation": "Compare the advertised price with the final checkout total.",
    },
    "confirmshaming": {
        "regex": re.compile(
            r"\b(no thanks,?\s+i\s+(?:don['’]?t|do not)\s+want|"
            r"no,?\s+i\s+(?:love|like)\s+paying\s+(?:full|more)|"
            r"no thanks,?\s+i\s+prefer\s+(?:paying|to pay)\s+(?:the\s+)?(?:full price|more)|"
            r"i prefer to pay more|no,?\s+i hate|miss out on savings|"
            r"i\s+(?:don['’]?t|do not)\s+care about (?:saving|savings|discounts?))\b",
            re.I,
        ),
        "explanation": "The opt-out wording may use guilt or shame to influence a choice. Review the surrounding dialog before concluding.",
        "harm": "Emotionally loaded opt-out wording may make it harder to decline an offer freely.",
        "recommendation": "Review the opt-in and opt-out choices and choose based on your preference.",
    },
    "misleading_information": {
        "regex": re.compile(
            r"\b(100% guaranteed|risk[- ]free|free forever|no hidden fees|"
            r"lowest price ever|guaranteed best price|best price guaranteed|"
            r"guaranteed lowest prices?|always the cheapest|lowest prices? anywhere|"
            r"lowest price (?:you(?:'|’)ll|you will) find|"
            r"never pay (?:a )?(?:fee|shipping))\b",
            re.I,
        ),
        "explanation": "An absolute promotional claim was found. Its accuracy cannot be established from the phrase alone.",
        "harm": "Unqualified claims may create expectations that are not supported by the available context.",
        "recommendation": "Check the terms and compare the claim with the full offer details.",
    },
}

RULE_COUNT = len(PATTERNS)


def evaluate_element(element: dict[str, Any]) -> list[dict[str, Any]]:
    if not element.get("visible", True):
        return []
    text = str(element.get("text", "")).strip()
    context = str(element.get("context", "")).strip()
    combined = f"{text} {context}".strip()
    if not combined:
        return []

    findings = []
    for category, spec in PATTERNS.items():
        match = spec["regex"].search(combined)
        if not match:
            continue
        findings.append(
            {
                "category": category,
                "status": "potential_concern",
                "detection_source": ["contextual_rule"],
                "risk_level": "medium" if category in ("hidden_costs", "confirmshaming") else "low",
                "evidence": [match.group(0), *([context[:240]] if context else [])],
                "explanation": spec["explanation"],
                "potential_harm": spec["harm"],
                "recommendation": spec["recommendation"],
            }
        )
    return findings
