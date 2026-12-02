from typing import TypedDict, Optional
from backend.agents.schemas import (
    ClassificationResult, RootCauseResult, RemediationPlanResult,
    SafetyValidationResult, ExecutionResult, ValidationResult, LearningResult,
)


class IncidentState(TypedDict, total=False):
    incident_id: str
    evidence: str
    classification: Optional[ClassificationResult]
    root_cause: Optional[RootCauseResult]
    remediation_plan: Optional[RemediationPlanResult]
    safety_validation: Optional[SafetyValidationResult]
    execution_result: Optional[ExecutionResult]
    validation_result: Optional[ValidationResult]
    learning_result: Optional[LearningResult]
    retry_count: int
    status: str  # OPEN, RESOLVED, ESCALATED, RETRY
    branch: Optional[str]
    base_branch: Optional[str]
    repository: Optional[str]
    last_commit_sha: Optional[str]
    github_token: Optional[str]
    gemini_api_key: Optional[str]
