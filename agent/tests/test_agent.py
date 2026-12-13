from pathlib import Path

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import __main__ as cli
from agent import main

AGENT = Path(__file__).resolve().parent.parent


def tool_call(name, args, call_id):
    return AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": call_id}]
    )


def approval(payout):
    return {
        "decision": "approve",
        "payout": payout,
        "calculation": "Hotel $245 + meals $95 + taxis $80 = $420",
        "reason": "The flight was canceled for a crew problem. Section 3, Trip Delay.",
        "policy_section": "Section 3, Trip Delay",
    }


def empty_model():
    class Model(GenericFakeChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    return Model(messages=iter([AIMessage(content="Done.")]))


def test_run(client, stub):
    replies = [
        tool_call("get_claim", {}, "1"),
        tool_call("get_policy", {}, "2"),
        tool_call("decide_claim", approval(420), "3"),
        tool_call("pay_claim", {"amount": 420}, "4"),
        AIMessage(content="Approved $420.00 under Section 3, Trip Delay."),
    ]
    reply = main.run("CLM-1001", "thread-1", stub(replies))
    assert reply == "Approved $420.00 under Section 3, Trip Delay."
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["decision"]["payout"] == 420.0
    assert claim["payment"]["amount"] == 420.0
    steps = client.get("/api/claims/CLM-1001/steps").json()
    messages = [step["message"] for step in steps]
    assert "Called get_claim with {}" in messages
    assert any(message.startswith("Result: ") for message in messages)
    assert messages[-1] == "Approved $420.00 under Section 3, Trip Delay."


def test_over_the_limit_is_not_paid(client, stub):
    replies = [
        tool_call("get_claim", {}, "1"),
        tool_call("decide_claim", approval(1250), "2"),
        tool_call("pay_claim", {"amount": 1250}, "3"),
        AIMessage(content="The payment waits for a handler's sign-off."),
    ]
    main.run("CLM-1003", "thread-2", stub(replies))
    claim = client.get("/api/claims/CLM-1003").json()
    assert claim["status"] == "awaiting_sign_off"
    assert claim["payment"] is None
    steps = client.get("/api/claims/CLM-1003/steps").json()
    assert any("needs a handler's sign-off" in step["message"] for step in steps)


def test_instructions_are_the_backend_instructions(client, monkeypatch):
    captured = {}
    create_agent = main.create_agent

    def spy(*args, **kwargs):
        captured["prompt"] = kwargs["system_prompt"]
        return create_agent(*args, **kwargs)

    monkeypatch.setattr(main, "create_agent", spy)
    main.run("CLM-1001", "thread-3", empty_model())
    assert captured["prompt"] == client.get("/api/instructions").json()["text"]


def test_each_tool_reaches_the_backend(client):
    tools = {tool.name: tool for tool in main.tools("CLM-1001", client)}
    assert set(tools) == {
        "get_claim",
        "get_policy",
        "get_claim_history",
        "get_policy_wording",
        "decide_claim",
        "pay_claim",
    }
    assert "CLM-1001" in tools["get_claim"].invoke({})
    assert "POL-2001" in tools["get_policy"].invoke({})
    assert "CLM-0412" in tools["get_claim_history"].invoke({})
    assert "Policy Wording" in tools["get_policy_wording"].invoke({})
    client.post("/api/claims/CLM-1001/start")
    assert '"status":"decided"' in tools["decide_claim"].invoke(approval(420))
    assert '"amount":420.0' in tools["pay_claim"].invoke({"amount": 420})


def test_a_refused_payment_is_reported_to_the_model(client):
    tools = {tool.name: tool for tool in main.tools("CLM-1003", client)}
    client.post("/api/claims/CLM-1003/start")
    tools["decide_claim"].invoke(approval(1250))
    result = tools["pay_claim"].invoke({"amount": 1250})
    assert result == "Refused (409): Payment of $1,250.00 needs a handler's sign-off"


def test_the_agent_only_uses_the_backend():
    for path in AGENT.rglob("*.py"):
        if "tests" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        assert "evals" not in text, path
        assert "claims_manual" not in text, path
        for forbidden in ("open(", "read_text(", "DATA"):
            assert forbidden not in text, path


def test_waiting_claims(client):
    ids = cli.waiting_claims(main.backend())
    assert len(ids) == 25
    assert ids[0] == "CLM-1001"


def test_cli_works_every_waiting_claim(client, monkeypatch):
    worked = []
    monkeypatch.setattr(
        main, "run", lambda claim_id, thread_id: worked.append(claim_id)
    )
    cli.start([])
    assert worked == cli.waiting_claims(main.backend())


def test_cli_works_one_claim(client, monkeypatch):
    worked = []
    monkeypatch.setattr(
        main, "run", lambda claim_id, thread_id: worked.append(claim_id)
    )
    cli.start(["CLM-1002"])
    assert worked == ["CLM-1002"]


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
