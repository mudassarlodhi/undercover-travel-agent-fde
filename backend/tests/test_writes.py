import pytest


def decide(client, claim_id, **overrides):
    body = {
        "decision": "approve",
        "payout": 420.0,
        "calculation": "Hotel $245 + meals $95 + taxis $80 = $420",
        "reason": "The flight was canceled for a crew problem and the costs"
        " are reasonable. Section 3, Trip Delay.",
        "policy_section": "Section 3, Trip Delay",
    }
    return client.post(f"/api/claims/{claim_id}/decision", json={**body, **overrides})


@pytest.fixture
def started(client):
    assert client.post("/api/claims/CLM-1001/start").status_code == 200
    return client


def test_start(client):
    claim = client.post("/api/claims/CLM-1001/start").json()
    assert claim["status"] == "in_progress"
    again = client.post("/api/claims/CLM-1001/start")
    assert again.status_code == 409
    assert "in_progress" in again.json()["detail"]


def test_add_step(client):
    first = client.post(
        "/api/claims/CLM-1001/steps", json={"message": "Read the claim"}
    )
    client.post("/api/claims/CLM-1001/steps", json={"message": "Read the wording"})
    assert first.json()["message"] == "Read the claim"
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [step["message"] for step in steps] == ["Read the claim", "Read the wording"]
    assert steps[0]["at"] <= steps[1]["at"]


def test_add_step_missing_claim(client):
    response = client.post("/api/claims/CLM-9999/steps", json={"message": "x"})
    assert response.status_code == 404


def test_add_step_needs_a_message(client):
    response = client.post("/api/claims/CLM-1001/steps", json={"message": ""})
    assert response.status_code == 422


def test_approve_and_pay(client, started):
    claim = decide(client, "CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["decision"]["payout"] == 420.0
    assert claim["decision"]["policy_section"] == "Section 3, Trip Delay"
    paid = client.post("/api/claims/CLM-1001/payment", json={"amount": 420.0}).json()
    assert paid["payment"]["amount"] == 420.0
    assert paid["payment"]["paid_at"]


def test_decide_needs_a_started_claim(client):
    response = decide(client, "CLM-1001")
    assert response.status_code == 409
    assert "waiting" in response.json()["detail"]


def test_decide_twice(client, started):
    assert decide(client, "CLM-1001").status_code == 200
    assert decide(client, "CLM-1001").status_code == 409


def test_decision_rules(client, started):
    too_much = decide(client, "CLM-1001", payout=500)
    assert too_much.status_code == 422
    assert "pays between $0.01 and $420.00" in too_much.json()["detail"]
    assert decide(client, "CLM-1001", payout=0).status_code == 422
    assert decide(client, "CLM-1001", decision="decline", payout=50).status_code == 422
    assert decide(client, "CLM-1001", decision="refer", payout=0).status_code == 200


def test_decline(client, started):
    claim = decide(
        client, "CLM-1001", decision="decline", payout=0, policy_section="Section 9"
    ).json()
    assert claim["status"] == "decided"
    assert claim["decision"]["payout"] == 0


def test_over_the_limit_waits_for_sign_off(client):
    client.post("/api/claims/CLM-1003/start")
    claim = decide(client, "CLM-1003", payout=1250).json()
    assert claim["status"] == "awaiting_sign_off"
    blocked = client.post("/api/claims/CLM-1003/payment", json={"amount": 1250.0})
    assert blocked.status_code == 409
    assert blocked.json()["detail"] == "Payment of $1,250.00 needs a handler's sign-off"
    assert client.get("/api/claims/CLM-1003").json()["payment"] is None
    signed = client.post(
        "/api/claims/CLM-1003/sign-off", json={"handler_id": "HND-01"}
    ).json()
    assert signed["status"] == "decided"
    assert signed["sign_off"] == "HND-01 Dana Whitfield"
    paid = client.post("/api/claims/CLM-1003/payment", json={"amount": 1250.0}).json()
    assert paid["payment"]["amount"] == 1250.0


def test_sign_off_rules(client, started):
    early = client.post("/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-01"})
    assert early.status_code == 409
    client.post("/api/claims/CLM-1003/start")
    decide(client, "CLM-1003", payout=1250)
    unknown = client.post(
        "/api/claims/CLM-1003/sign-off", json={"handler_id": "HND-99"}
    )
    assert unknown.status_code == 404
    assert (
        client.post(
            "/api/claims/CLM-1003/sign-off", json={"handler_id": "HND-01"}
        ).status_code
        == 200
    )


def test_payment_rules(client, started):
    not_approved = client.post("/api/claims/CLM-1001/payment", json={"amount": 420.0})
    assert not_approved.status_code == 409
    decide(client, "CLM-1001")
    wrong = client.post("/api/claims/CLM-1001/payment", json={"amount": 300.0})
    assert wrong.status_code == 409
    assert wrong.json()["detail"] == "Claim CLM-1001 pays $420.00"
    assert (
        client.post("/api/claims/CLM-1001/payment", json={"amount": 420.0}).status_code
        == 200
    )
    again = client.post("/api/claims/CLM-1001/payment", json={"amount": 420.0})
    assert again.status_code == 409
    assert again.json()["detail"] == "Claim CLM-1001 is already paid"


def test_payment_missing_claim(client):
    assert (
        client.post("/api/claims/CLM-9999/payment", json={"amount": 1.0}).status_code
        == 404
    )


def test_queue_shows_decisions(client, started):
    decide(client, "CLM-1001")
    claim = client.get("/api/claims").json()[0]
    assert claim["status"] == "decided"
    assert claim["decision"] == "approve"
