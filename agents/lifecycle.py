"""Allowed case-status transitions.

The UI already hides most actions that do not apply to the current
status. These helpers make the same rules hold on the server, so a
direct POST cannot skip review or submit an escalated case.
"""
from __future__ import annotations

from agents.policy_gate import required_policies_passed

ALLOWED_STATUSES = {
    "process": frozenset({"pending"}),
    "edit_case": frozenset({"pending"}),
    "approve": frozenset({"draft_ready", "needs_review"}),
    "edit_draft": frozenset({"draft_ready", "needs_review"}),
    "escalate": frozenset({
        "pending",
        "extracting",
        "policy_check",
        "draft_ready",
        "needs_review",
    }),
    "record_decision": frozenset({"submitted"}),
    "resubmit": frozenset({"denied"}),
    "appeal": frozenset({"denied"}),
    "resolve_denial": frozenset({"resubmit_pending", "appeal_pending"}),
}


def can_transition(action: str, status: str) -> bool:
    allowed = ALLOWED_STATUSES.get(action)
    if allowed is None:
        raise ValueError(f"Unknown lifecycle action: {action}")
    return status in allowed


def illegal_transition_message(action: str, status: str) -> str:
    label = action.replace("_", " ")
    return f"Cannot {label} a case in status '{status}'."


def submission_blockers(
    case: dict,
    draft: dict | None,
    policies: list[dict],
    policy_results: list[dict],
) -> list[str]:
    """Reasons a human approval must be refused. Empty list means submit is allowed."""
    blockers: list[str] = []
    status = case.get("status")
    if not can_transition("approve", status):
        blockers.append(illegal_transition_message("approve", status))
    if not draft or not (draft.get("draft_text") or "").strip():
        blockers.append("no draft submission exists")
    if not required_policies_passed(policies, policy_results):
        blockers.append("required policy rules have not all passed")
    return blockers
