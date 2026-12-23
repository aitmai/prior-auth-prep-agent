import agents.pipeline as pipeline
from tests.fakes import FakeStore


POLICIES = [
    {
        "id": "p1",
        "payer_name": "Aetna PPO",
        "service_category": "imaging_mri",
        "rule_name": "conservative_treatment_first",
        "rule_description": "Need 6 weeks of conservative treatment.",
        "is_required": True,
    }
]


def _store_with_pending_case():
    store = FakeStore()
    store.add_case(id="case-1", status="pending")
    store.policies = list(POLICIES)
    return store


def _patch_pipeline(monkeypatch, store, policy_results, fields=None, draft="draft text"):
    monkeypatch.setattr(pipeline, "query", store.query)
    monkeypatch.setattr(
        pipeline,
        "extract_fields",
        lambda note: fields if fields is not None else [{"field_name": "dx", "field_value": "M54.16"}],
    )
    monkeypatch.setattr(pipeline, "check_policy", lambda fields, rules: policy_results)
    monkeypatch.setattr(pipeline, "draft_submission", lambda summary: draft)


def test_complete_pass_reaches_needs_review(monkeypatch):
    store = _store_with_pending_case()
    _patch_pipeline(
        monkeypatch,
        store,
        [{"rule_name": "conservative_treatment_first", "passed": True, "notes": "ok"}],
    )

    result = pipeline.run_pipeline("case-1")

    assert result["status"] == "needs_review"
    assert store.cases["case-1"]["status"] == "needs_review"
    assert len(store.drafts) == 1
    assert store.policy_check_results[0]["passed"] is True


def test_omitted_rule_escalates_and_does_not_draft(monkeypatch):
    store = _store_with_pending_case()
    store.policies.append(
        {
            "id": "p2",
            "payer_name": "Aetna PPO",
            "service_category": "imaging_mri",
            "rule_name": "site_documented",
            "rule_description": "Site of service must be documented.",
            "is_required": True,
        }
    )
    _patch_pipeline(
        monkeypatch,
        store,
        [{"rule_name": "conservative_treatment_first", "passed": True, "notes": "ok"}],
    )

    result = pipeline.run_pipeline("case-1")

    assert result["status"] == "escalated"
    assert store.cases["case-1"]["status"] == "escalated"
    assert store.drafts == []
    assert "site_documented" in result["message"]


def test_pipeline_refuses_to_rerun_a_case_that_is_not_pending(monkeypatch):
    store = FakeStore()
    store.add_case(id="case-1", status="needs_review")
    monkeypatch.setattr(pipeline, "query", store.query)

    result = pipeline.run_pipeline("case-1")

    assert result["status"] == "error"
    assert store.cases["case-1"]["status"] == "needs_review"
    assert store.extracted_fields == []
