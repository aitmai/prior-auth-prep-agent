from agents.policy_check_agent import any_rule_failed
from agents.policy_gate import evaluate_policy_check, required_policies_passed


POLICIES = [
    {"id": "p1", "rule_name": "step_therapy", "is_required": True},
    {"id": "p2", "rule_name": "site_of_care", "is_required": True},
]


def test_complete_passing_results_are_accepted():
    results = [
        {"rule_name": "step_therapy", "passed": True, "notes": "ok"},
        {"rule_name": "site_of_care", "passed": True, "notes": "ok"},
    ]
    evaluation = evaluate_policy_check(results, POLICIES)
    assert evaluation["failed"] is False
    assert evaluation["complete"] is True
    assert [row["policy_id"] for row in evaluation["normalized"]] == ["p1", "p2"]


def test_missing_rule_is_incomplete_even_if_returned_rules_passed():
    """The old gate only asked whether any returned rule failed. A model
    that omitted a rule used to look like a full pass."""
    results = [{"rule_name": "step_therapy", "passed": True, "notes": "ok"}]
    evaluation = evaluate_policy_check(results, POLICIES)
    assert evaluation["failed"] is True
    assert evaluation["complete"] is False
    assert "site_of_care" in evaluation["reason"]


def test_string_false_is_not_treated_as_a_pass():
    results = [
        {"rule_name": "step_therapy", "passed": "false", "notes": "no"},
        {"rule_name": "site_of_care", "passed": True, "notes": "ok"},
    ]
    evaluation = evaluate_policy_check(results, POLICIES)
    assert evaluation["failed"] is True
    assert "boolean" in evaluation["reason"]
    assert any_rule_failed(results) is True


def test_unknown_and_duplicate_rules_fail_closed():
    unknown = evaluate_policy_check(
        [
            {"rule_name": "step_therapy", "passed": True},
            {"rule_name": "site_of_care", "passed": True},
            {"rule_name": "invented_rule", "passed": True},
        ],
        POLICIES,
    )
    duplicate = evaluate_policy_check(
        [
            {"rule_name": "step_therapy", "passed": True},
            {"rule_name": "step_therapy", "passed": False},
            {"rule_name": "site_of_care", "passed": True},
        ],
        POLICIES,
    )
    assert unknown["failed"] is True
    assert duplicate["failed"] is True


def test_failed_rule_still_escalates_when_output_is_complete():
    results = [
        {"rule_name": "step_therapy", "passed": False, "notes": "no trial"},
        {"rule_name": "site_of_care", "passed": True, "notes": "ok"},
    ]
    evaluation = evaluate_policy_check(results, POLICIES)
    assert evaluation["complete"] is True
    assert evaluation["failed"] is True
    assert "step_therapy" in evaluation["reason"]


def test_required_policies_passed_needs_every_required_rule():
    assert required_policies_passed(POLICIES, [{"policy_id": "p1", "passed": True}]) is False
    assert required_policies_passed(
        POLICIES,
        [{"policy_id": "p1", "passed": True}, {"policy_id": "p2", "passed": True}],
    ) is True
