"""Shared state schema passed through the LangGraph operations workflow."""

from typing import Any, Dict, List, Optional, TypedDict


class OperationsState(TypedDict, total=False):
    thread_id: str
    report_id: int
    namespace: str
    target_deployment: Optional[str]
    requested_by: str
    status: str

    # Stage outputs from the 6 agents
    discovery: Dict[str, Any]
    diagnostics: Dict[str, Any]
    capacity: Dict[str, Any]
    manifest: Dict[str, Any]
    policy: Dict[str, Any]

    # Human-in-the-loop gate
    approval_status: str  # awaiting_approval | approved | rejected | not_required
    approval_decision_by: Optional[str]
    approval_comment: Optional[str]

    # Controlled remediation & post-remediation verification
    remediation_results: List[Dict[str, Any]]
    verification: Dict[str, Any]
    final_report: str
    errors: List[str]
