from typing import Iterable

def summarize_risk(findings: Iterable[dict]) -> str:
    levels = [f.get("risk_level", "low") for f in findings]
    if "high" in levels:
        return "high"
    if "medium" in levels:
        return "medium"
    return "low"
