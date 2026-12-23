from agents.lifecycle import can_transition, submission_blockers


POLICIES = [{"id": "p1", "rule_name": "step_therapy", "is_required": True}]
PASSING = [{"policy_id": "p1", "passed": True}]
DRAFT = {"draft_text": "Requesting authorization."}


def test_approve_is_only_allowed_from_review_statuses():
    assert can_transition("approve", "needs_review") is True
    assert can_transition("approve", "draft_ready") is True
    assert can_transition("approve", "escalated") is False
    assert can_transition("approve", "pending") is False
    assert can_transition("approve", "submitted") is False


def test_pipeline_and_decision_actions_are_status_scoped():
    assert can_transition("process", "pending") is True
    assert can_transition("process", "needs_review") is False
    assert can_transition("record_decision", "submitted") is True
    assert can_transition("record_decision", "needs_review") is False
    assert can_transition("resubmit", "denied") is True
    assert can_transition("resolve_denial", "appeal_pending") is True


def test_submission_requires_review_status_draft_and_passing_policies():
    case = {"status": "needs_review"}
    assert submission_blockers(case, DRAFT, POLICIES, PASSING) == []

    escalated = submission_blockers({"status": "escalated"}, DRAFT, POLICIES, PASSING)
    assert any("escalated" in reason for reason in escalated)

    missing_draft = submission_blockers(case, None, POLICIES, PASSING)
    assert "no draft submission exists" in missing_draft

    missing_policy = submission_blockers(case, DRAFT, POLICIES, [])
    assert "required policy rules have not all passed" in missing_policy
