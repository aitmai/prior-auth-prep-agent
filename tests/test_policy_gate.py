import pytest

from agents.policy_gate import UNRESOLVED_NOTE, evaluate

STEP = {"id": 1, "rule_name": "step_therapy"}
SITE = {"id": 2, "rule_name": "site_of_care"}


def result(name, passed=True, notes="ok"):
    return {"rule_name": name, "passed": passed, "notes": notes}


def test_every_rule_passed_can_proceed():
    decision = evaluate([STEP, SITE], [result("site_of_care"), result("step_therapy")])
    assert decision.can_proceed
    assert decision.reason == ""


def test_failed_rule_blocks_and_keeps_the_models_note():
    decision = evaluate([STEP, SITE], [result("step_therapy"), result("site_of_care", False, "home")])
    assert not decision.can_proceed
    assert decision.reason == "Policy check failed: site_of_care"
    assert decision.verdicts[1].notes == "home"


def test_omitted_rule_blocks():
    decision = evaluate([STEP, SITE], [result("step_therapy")])
    assert not decision.can_proceed
    assert decision.reason == "No usable verdict for: site_of_care"
    assert decision.verdicts[1].notes == UNRESOLVED_NOTE


@pytest.mark.parametrize("value", ["false", "true", 1, 0, None, [], {}])
def test_non_boolean_verdict_blocks(value):
    decision = evaluate([STEP], [result("step_therapy", value)])
    assert not decision.can_proceed
    assert decision.reason == "No usable verdict for: step_therapy"


def test_missing_passed_key_blocks():
    assert not evaluate([STEP], [{"rule_name": "step_therapy"}]).can_proceed


@pytest.mark.parametrize("second", [True, False])
def test_duplicate_verdicts_block(second):
    decision = evaluate([STEP], [result("step_therapy"), result("step_therapy", second)])
    assert decision.reason == "No usable verdict for: step_therapy"


@pytest.mark.parametrize("name", ["made_up", None, ["step_therapy"]])
def test_result_for_a_rule_not_on_file_blocks(name):
    decision = evaluate([STEP], [result("step_therapy"), result(name)])
    assert not decision.can_proceed
    assert "not on file" in decision.reason


def test_policies_sharing_a_name_block():
    twin = {"id": 3, "rule_name": "step_therapy"}
    assert not evaluate([STEP, twin], [result("step_therapy")]).can_proceed


def test_no_policies_or_no_results_block():
    assert not evaluate([], []).can_proceed
    assert not evaluate([STEP], []).can_proceed


def test_reason_reports_failed_and_unresolved_separately():
    decision = evaluate([STEP, SITE], [result("step_therapy", False)])
    assert decision.reason == (
        "Policy check failed: step_therapy; No usable verdict for: site_of_care"
    )


def test_non_string_notes_are_dropped():
    decision = evaluate([STEP], [result("step_therapy", notes={"a": 1})])
    assert decision.can_proceed
    assert decision.verdicts[0].notes is None
