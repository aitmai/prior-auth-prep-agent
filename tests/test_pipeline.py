"""Runs the real pipeline, parser and gate. Only the Claude call and the
database are replaced."""
import json

import pytest

from agents import draft_agent, extraction_agent, pipeline, policy_check_agent

CASE = {
    "chart_note_text": "Methotrexate for 6 months, inadequate response.",
    "payer_name": "Aetna PPO",
    "service_category": "biologic_infusion",
    "patient_age": 54,
    "service_description": "Biologic infusion",
    "diagnosis_code": "M06.9",
    "procedure_code": "J1745",
}
POLICIES = [
    {"id": 1, "rule_name": "step_therapy", "rule_description": "Tried a DMARD first"},
    {"id": 2, "rule_name": "site_of_care", "rule_description": "Outpatient center only"},
]
STEP_OK = {"rule_name": "step_therapy", "passed": True, "notes": "6 months of methotrexate"}
SITE_OK = {"rule_name": "site_of_care", "passed": True, "notes": "Outpatient center"}
FIELDS = json.dumps([{"field_name": "Prior therapy", "field_value": "Methotrexate"}])


class FakeDb:
    def __init__(self):
        self.statuses, self.events, self.policy_results, self.drafts = [], [], [], []

    def query(self, sql, params=None, fetch=True):
        if "FROM cases" in sql:
            return [CASE]
        if "FROM policies" in sql:
            return POLICIES
        if sql.startswith("UPDATE cases"):
            self.statuses.append(params[0])
        elif "INTO case_events" in sql:
            self.events.append(params[-1])
        elif "INTO policy_check_results" in sql:
            self.policy_results.append(params[1:3])
        elif "INTO drafts" in sql:
            self.drafts.append(params[1])
        elif "INTO extracted_fields" not in sql:
            raise AssertionError(f"Unexpected SQL: {sql}")


@pytest.fixture
def run(monkeypatch):
    def _run(policy_output, extraction_output=FIELDS):
        db = FakeDb()
        monkeypatch.setattr(pipeline, "query", db.query)
        monkeypatch.setattr(extraction_agent, "call_claude", lambda *a: extraction_output)
        monkeypatch.setattr(policy_check_agent, "call_claude", lambda *a: policy_output)
        monkeypatch.setattr(draft_agent, "call_claude", lambda *a: "Draft text")
        return pipeline.run_pipeline("case-1"), db

    return _run


def test_all_rules_passed_reaches_review_with_a_draft(run):
    outcome, db = run(json.dumps([STEP_OK, SITE_OK]))
    assert outcome["status"] == "needs_review"
    assert db.statuses == ["extracting", "policy_check", "draft_ready", "needs_review"]
    assert db.policy_results == [(1, True), (2, True)]
    assert db.drafts == ["Draft text"]


@pytest.mark.parametrize(
    "policy_output",
    [
        pytest.param(json.dumps([STEP_OK, {**SITE_OK, "passed": False}]), id="rule-failed"),
        pytest.param(json.dumps([STEP_OK]), id="rule-omitted"),
        pytest.param(json.dumps([STEP_OK, {**SITE_OK, "passed": "false"}]), id="string-false"),
        pytest.param(json.dumps([STEP_OK, {**SITE_OK, "rule_name": "Site of care"}]), id="renamed"),
        pytest.param(json.dumps(STEP_OK), id="object-not-array"),
        pytest.param("I can't check this.", id="prose"),
    ],
)
def test_unclear_or_failed_policy_check_escalates_without_a_draft(run, policy_output):
    outcome, db = run(policy_output)
    assert outcome["status"] == db.statuses[-1] == "escalated"
    assert "site_of_care" in outcome["message"]
    assert outcome["message"] in db.events
    assert (2, False) in db.policy_results  # the reviewer sees the rule, not a gap
    assert db.drafts == []


def test_malformed_extraction_escalates_instead_of_crashing(run):
    outcome, db = run(json.dumps([STEP_OK, SITE_OK]), extraction_output='["Methotrexate"]')
    assert outcome["status"] == db.statuses[-1] == "escalated"
