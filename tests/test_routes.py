import pytest

from models import User
from tests.fakes import FakeStore


@pytest.fixture
def store():
    fake = FakeStore()
    fake.add_case(
        id="case-review",
        status="needs_review",
        payer_name="Aetna PPO",
        service_category="imaging_mri",
    )
    fake.add_case(
        id="case-escalated",
        status="escalated",
        payer_name="Aetna PPO",
        service_category="imaging_mri",
    )
    fake.policies = [
        {
            "id": "p1",
            "payer_name": "Aetna PPO",
            "service_category": "imaging_mri",
            "rule_name": "conservative_treatment_first",
            "rule_description": "Need 6 weeks of conservative treatment.",
            "is_required": True,
        }
    ]
    fake.drafts = [
        {"case_id": "case-review", "version": 1, "draft_text": "Please authorize MRI."},
        {"case_id": "case-escalated", "version": 1, "draft_text": "Please authorize MRI."},
    ]
    fake.policy_check_results = [
        {"case_id": "case-review", "policy_id": "p1", "passed": True, "notes": "ok"},
        {"case_id": "case-escalated", "policy_id": "p1", "passed": False, "notes": "missing"},
    ]
    return fake


@pytest.fixture
def client(monkeypatch, store):
    import routes.cases as cases_routes
    from app import create_app

    monkeypatch.setattr(cases_routes, "query", store.query)

    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["SECRET_KEY"] = "test-secret"

    user_row = {
        "id": "user-1",
        "username": "staff1",
        "role": "staff",
        "password_hash": "unused",
    }

    @app.login_manager.user_loader
    def load_user(user_id):
        return User(user_row) if user_id == "user-1" else None

    test_client = app.test_client()
    with test_client.session_transaction() as session:
        session["_user_id"] = "user-1"
        session["_fresh"] = True
    return test_client


def test_approve_submits_a_complete_review_case(client, store):
    response = client.post("/case/case-review/approve", follow_redirects=False)
    assert response.status_code == 302
    assert store.cases["case-review"]["status"] == "submitted"


def test_approve_refuses_review_case_without_passing_policies(client, store):
    store.policy_check_results = [
        row for row in store.policy_check_results if row["case_id"] != "case-review"
    ]
    response = client.post("/case/case-review/approve", follow_redirects=True)
    assert response.status_code == 200
    assert store.cases["case-review"]["status"] == "needs_review"
    assert b"required policy rules have not all passed" in response.data


def test_approve_refuses_an_escalated_case(client, store):
    response = client.post("/case/case-escalated/approve", follow_redirects=True)
    assert response.status_code == 200
    assert store.cases["case-escalated"]["status"] == "escalated"
    assert b"Cannot submit" in response.data


def test_escalated_case_page_does_not_offer_submit(client, store, monkeypatch):
    import routes.cases as cases_routes

    monkeypatch.setattr(cases_routes, "query", store.query)
    response = client.get("/case/case-escalated")
    assert response.status_code == 200
    assert b"Approve and submit" not in response.data
    assert b"cannot be submitted" in response.data
