import json
from pathlib import Path

from backend import db
from backend.main import app

BACKEND = Path(__file__).resolve().parent.parent


def test_seed_counts(conn):
    assert conn.execute("SELECT count(*) FROM claims").fetchone()[0] == 25
    assert conn.execute("SELECT count(*) FROM policies").fetchone()[0] == 50
    assert conn.execute("SELECT count(*) FROM handlers").fetchone()[0] == 3
    assert conn.execute("SELECT count(DISTINCT status) FROM claims").fetchone()[0] == 1
    assert conn.execute("SELECT status FROM claims LIMIT 1").fetchone()[0] == "waiting"


def test_connect_seeds_once(tmp_path, monkeypatch):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "once.db"))
    first = db.connect()
    first.execute("UPDATE claims SET status = 'decided'")
    first.commit()
    first.close()
    second = db.connect()
    assert (
        second.execute("SELECT status FROM claims LIMIT 1").fetchone()[0] == "decided"
    )
    second.close()


def test_list_claims(client):
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert [claim["claim_id"] for claim in claims] == sorted(
        claim["claim_id"] for claim in claims
    )
    first = claims[0]
    assert first["claim_id"] == "CLM-1001"
    assert first["customer_name"] == "Maya Patel"
    assert first["amount_claimed"] == 420.0
    assert first["status"] == "waiting"
    assert first["decision"] is None


def test_get_claim(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["claim_type"] == "trip_delay"
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert claim["documents"][0]["name"] == "Meridian Air cancellation notice"
    assert claim["decision"] is None
    assert claim["payment"] is None
    assert claim["sign_off"] is None


def test_get_claim_missing(client):
    response = client.get("/api/claims/CLM-9999")
    assert response.status_code == 404
    assert response.json()["detail"] == "No claim CLM-9999"


def test_get_policy(client):
    policy = client.get("/api/claims/CLM-1001/policy").json()
    assert policy["policy_id"] == "POL-2001"
    assert policy["plan"] == "premium"
    assert policy["trip"]["destination"] == "Rome, Italy"
    assert policy["travelers"] == ["Maya Patel"]
    assert policy["add_ons"] == []


def test_get_claim_history_is_personal_data_free(client):
    history = client.get("/api/claims/CLM-1001/history").json()
    assert history["customer_name"] == "Maya Patel"
    assert history["previous_claims"][0]["claim_id"] == "CLM-0412"
    text = json.dumps(history)
    for field in ("address", "phone", "email", "date_of_birth"):
        assert field not in text


def test_get_steps_empty(client):
    assert client.get("/api/claims/CLM-1001/steps").json() == []


def test_get_steps_missing_claim(client):
    assert client.get("/api/claims/CLM-9999/steps").status_code == 404


def test_policy_wording(client):
    text = client.get("/api/policy-wording").json()["text"]
    assert text.startswith("# UnderCover Travel Insurance: Policy Wording")


def test_instructions(client):
    text = client.get("/api/instructions").json()["text"]
    assert "UnderCover Agent" in text


def test_handlers(client):
    handlers = client.get("/api/handlers").json()
    assert [handler["handler_id"] for handler in handlers] == [
        "HND-01",
        "HND-02",
        "HND-03",
    ]
    assert handlers[0]["name"] == "Dana Whitfield"
    assert handlers[0]["can_approve_over_limit"] is True


def test_reset_data(client, conn):
    conn.execute("UPDATE claims SET status = 'decided'")
    conn.commit()
    assert client.post("/api/reset").json() == {"claims": 25}
    assert client.get("/api/claims/CLM-1001").json()["status"] == "waiting"


def test_backend_never_reads_the_answer_key():
    for path in BACKEND.rglob("*.py"):
        if "tests" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        assert "evals" not in text, path
        assert "claims_manual" not in text, path


def test_every_operation_is_declared(client):
    operations = app.openapi()["paths"]
    for path, methods in operations.items():
        for method, route in methods.items():
            assert route["operationId"], (method, path)
            assert route["description"], (method, path)
            assert "\n" not in route["description"].strip(), (method, path)
            for parameter in route.get("parameters", []):
                assert parameter["required"] is True, (method, path)
