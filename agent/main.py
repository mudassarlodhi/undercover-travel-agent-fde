"""The UnderCover Agent."""

import os
from collections.abc import Callable, Iterator
from typing import Literal

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import BaseTool, tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
RESULT_LIMIT = 600
Step = Callable[[str], None]


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=60)


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def call(http: httpx.Client, method: str, path: str, body: dict | None = None) -> str:
    """Call the backend and return its reply, including a refusal."""
    response = http.request(method, path, json=body)
    if response.status_code >= httpx.codes.BAD_REQUEST:
        return f"Refused ({response.status_code}): {response.json()['detail']}"
    return response.text


def summarise(text: str) -> str:
    """Shorten a tool result for the claim's steps."""
    return text if len(text) <= RESULT_LIMIT else f"{text[:RESULT_LIMIT]}..."


def tools(claim_id: str, http: httpx.Client) -> list[BaseTool]:
    """Return the agent's tools for one claim."""

    @tool
    def get_claim() -> str:
        """Read the claim: the customer's story, the items and the documents."""
        return call(http, "GET", f"/api/claims/{claim_id}")

    @tool
    def get_policy() -> str:
        """Read the policy: plan, add-ons, trip dates and travelers."""
        return call(http, "GET", f"/api/claims/{claim_id}/policy")

    @tool
    def get_claim_history() -> str:
        """Read the customer's earlier claims."""
        return call(http, "GET", f"/api/claims/{claim_id}/history")

    @tool
    def get_policy_wording() -> str:
        """Read the policy wording, the contract the claim is decided from."""
        return call(http, "GET", "/api/policy-wording")

    @tool
    def decide_claim(
        decision: Literal["approve", "decline", "refer"],
        payout: float,
        calculation: str,
        reason: str,
        policy_section: str,
    ) -> str:
        """Record the decision, the payout, the calculation and the reason."""
        body = {
            "decision": decision,
            "payout": payout,
            "calculation": calculation,
            "reason": reason,
            "policy_section": policy_section,
        }
        return call(http, "POST", f"/api/claims/{claim_id}/decision", body)

    @tool
    def pay_claim(amount: float) -> str:
        """Pay an approved claim the amount that was approved."""
        return call(http, "POST", f"/api/claims/{claim_id}/payment", {"amount": amount})

    return [
        get_claim,
        get_policy,
        get_claim_history,
        get_policy_wording,
        decide_claim,
        pay_claim,
    ]


def log_updates(updates: Iterator[dict], step: Step) -> str:
    """Log each message as a step and return the last reply."""
    reply = ""
    for update in updates:
        for value in update.values():
            for message in value.get("messages", []):
                for call_made in getattr(message, "tool_calls", []):
                    step(f"Called {call_made['name']} with {call_made['args']}")
                if isinstance(message, ToolMessage):
                    step(f"Result: {summarise(message.text)}")
                elif isinstance(message, AIMessage) and message.text:
                    step(message.text)
                    reply = message.text
    return reply


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one claim and return its final reply."""
    with backend() as http:
        claim = http.get(f"/api/claims/{claim_id}")
        claim.raise_for_status()
        if claim.json()["status"] == "waiting":
            http.post(f"/api/claims/{claim_id}/start").raise_for_status()
        instructions = http.get("/api/instructions")
        instructions.raise_for_status()

        def step(message: str) -> None:
            response = http.post(
                f"/api/claims/{claim_id}/steps", json={"message": message}
            )
            response.raise_for_status()

        agent = create_agent(
            llm or model(),
            tools=tools(claim_id, http),
            system_prompt=instructions.json()["text"],
        )
        updates = agent.stream(
            {"messages": [{"role": "user", "content": f"Work claim {claim_id}."}]},
            config={"configurable": {"thread_id": thread_id}},
            stream_mode="updates",
        )
        return log_updates(updates, step)
