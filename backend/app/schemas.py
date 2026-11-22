from typing import Literal
from pydantic import BaseModel, Field, HttpUrl, ConfigDict

class PageElement(BaseModel):
    model_config = ConfigDict(extra="ignore")
    element_id: str = Field(default="", max_length=100)
    tag: str = Field(default="UNKNOWN", max_length=40)
    text: str = Field(default="", max_length=2000)
    context: str = Field(default="", max_length=2000)
    visible: bool = True
    selector: str | None = Field(default=None, max_length=500)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)

class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    page_url: str = Field(default="", max_length=2048)
    page_title: str = Field(default="", max_length=500)
    elements: list[PageElement] = Field(default_factory=list, max_length=300)
    diagnostics: dict[str, int] = Field(default_factory=dict)

class Finding(BaseModel):
    finding_id: str
    element_id: str
    category: Literal["fake_urgency", "false_scarcity", "hidden_costs", "confirmshaming", "misleading_information"]
    status: Literal["potential_concern", "insufficient_context", "corroborated_inconsistency"]
    detection_source: list[str]
    risk_level: Literal["low", "medium", "high"]
    evidence: list[str]
    explanation: str
    potential_harm: str
    recommendation: str

class AnalyzeSummary(BaseModel):
    total_findings: int
    risk_level: Literal["low", "medium", "high"]
    model_available: bool
    mode: Literal["ml_and_rules", "rules_only"]

class AnalyzeResponse(BaseModel):
    scan_id: str
    page_url: str
    summary: AnalyzeSummary
    findings: list[Finding]
    model_version: str
    diagnostics: dict[str, int] = Field(default_factory=dict)
