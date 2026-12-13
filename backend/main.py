"""The UnderCover backend."""

import json
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException

from backend import db
from backend.models import (
    AddStepRequest,
    Claim,
    ClaimHistory,
    ClaimSummary,
    DecideRequest,
    Decision,
    Document,
    Handler,
    Instructions,
    Item,
    Payment,
    PayRequest,
    Policy,
    PolicyWording,
    ResetResponse,
    SignOffRequest,
    Step,
)

INSTRUCTIONS = Path(__file__).resolve().parent / "instructions.md"

WAITING = "waiting"
IN_PROGRESS = "in_progress"
AWAITING_SIGN_OFF = "awaiting_sign_off"
DECIDED = "decided"

app = FastAPI(title="UnderCover")


def now() -> str:
    """Return the current time."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def money(amount: float) -> float:
    """Round an amount to cents."""
    return round(amount, 2)


def dollars(amount: float) -> str:
    """Format an amount as US dollars."""
    return f"${amount:,.2f}"


def database() -> Iterator[sqlite3.Connection]:
    """Open the database for one request."""
    conn = db.connect()
    try:
        yield conn
    finally:
        conn.close()


Database = Annotated[sqlite3.Connection, Depends(database)]


def claim_row(conn: sqlite3.Connection, claim_id: str) -> sqlite3.Row:
    """Return the claim, or 404 if there is no such claim."""
    row = conn.execute(
        "SELECT claims.*, customers.name AS customer_name"
        " FROM claims JOIN customers USING (customer_id)"
        " WHERE claims.claim_id = ?",
        (claim_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"No claim {claim_id}")
    return row


def decision_of(conn: sqlite3.Connection, claim_id: str) -> Decision | None:
    """Return the claim's decision, or None."""
    row = conn.execute(
        "SELECT * FROM decisions WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    return Decision(**dict(row)) if row else None


def payment_of(conn: sqlite3.Connection, claim_id: str) -> Payment | None:
    """Return the claim's payment, or None."""
    row = conn.execute(
        "SELECT amount, paid_at FROM payments WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    return Payment(**dict(row)) if row else None


def claim_model(conn: sqlite3.Connection, claim_id: str) -> Claim:
    """Return one claim in full."""
    row = claim_row(conn, claim_id)
    documents = conn.execute(
        "SELECT name, type, content FROM documents WHERE claim_id = ? ORDER BY id",
        (claim_id,),
    ).fetchall()
    decision = decision_of(conn, claim_id)
    sign_off = conn.execute(
        "SELECT sign_offs.handler_id || ' ' || handlers.name"
        " FROM sign_offs JOIN handlers USING (handler_id) WHERE claim_id = ?",
        (claim_id,),
    ).fetchone()
    return Claim(
        claim_id=row["claim_id"],
        policy_id=row["policy_id"],
        customer_id=row["customer_id"],
        customer_name=row["customer_name"],
        claim_type=row["claim_type"],
        submitted_on=row["submitted_on"],
        incident_date=row["incident_date"],
        incident_location=row["incident_location"],
        summary=row["summary"],
        story=row["story"],
        items=[Item(**item) for item in json.loads(row["items"])],
        amount_claimed=row["amount_claimed"],
        documents=[Document(**dict(document)) for document in documents],
        status=row["status"],
        decision=decision,
        payment=payment_of(conn, claim_id),
        sign_off=sign_off[0] if sign_off else None,
    )


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims(conn: Database) -> list[ClaimSummary]:
    """List the claims queue, in claim id order."""
    rows = conn.execute(
        "SELECT claims.claim_id, claims.claim_type, claims.summary,"
        " claims.amount_claimed, claims.status, customers.name AS customer_name,"
        " decisions.decision"
        " FROM claims JOIN customers USING (customer_id)"
        " LEFT JOIN decisions USING (claim_id)"
        " ORDER BY claims.claim_id"
    ).fetchall()
    return [ClaimSummary(**dict(row)) for row in rows]


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str, conn: Database) -> Claim:
    """Return one claim in full."""
    return claim_model(conn, claim_id)


@app.get("/api/claims/{claim_id}/policy", operation_id="get_policy")
def get_policy(claim_id: str, conn: Database) -> Policy:
    """Return the policy behind the claim."""
    claim = claim_row(conn, claim_id)
    row = conn.execute(
        "SELECT policies.*, customers.name AS customer_name"
        " FROM policies JOIN customers USING (customer_id) WHERE policy_id = ?",
        (claim["policy_id"],),
    ).fetchone()
    data = dict(row)
    data["add_ons"] = json.loads(data["add_ons"])
    data["trip"] = json.loads(data["trip"])
    data["travelers"] = json.loads(data["travelers"])
    return Policy(**data)


@app.get("/api/claims/{claim_id}/history", operation_id="get_claim_history")
def get_claim_history(claim_id: str, conn: Database) -> ClaimHistory:
    """Return the customer's earlier claims."""
    claim = claim_row(conn, claim_id)
    row = conn.execute(
        "SELECT customer_id, name, customer_since, previous_claims"
        " FROM customers WHERE customer_id = ?",
        (claim["customer_id"],),
    ).fetchone()
    return ClaimHistory(
        customer_id=row["customer_id"],
        customer_name=row["name"],
        customer_since=row["customer_since"],
        previous_claims=json.loads(row["previous_claims"]),
    )


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str, conn: Database) -> list[Step]:
    """List the agent's steps on the claim, in order."""
    claim_row(conn, claim_id)
    rows = conn.execute(
        "SELECT message, at FROM steps WHERE claim_id = ? ORDER BY id", (claim_id,)
    ).fetchall()
    return [Step(**dict(row)) for row in rows]


def set_status(conn: sqlite3.Connection, claim_id: str, status: str) -> None:
    """Set the claim's status."""
    conn.execute("UPDATE claims SET status = ? WHERE claim_id = ?", (status, claim_id))
    conn.commit()


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str, conn: Database) -> Claim:
    """Start work on a waiting claim."""
    row = claim_row(conn, claim_id)
    if row["status"] != WAITING:
        raise HTTPException(409, f"Claim {claim_id} is {row['status']}")
    set_status(conn, claim_id, IN_PROGRESS)
    return claim_model(conn, claim_id)


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, request: AddStepRequest, conn: Database) -> Step:
    """Log a step the agent took on the claim."""
    claim_row(conn, claim_id)
    at = now()
    conn.execute(
        "INSERT INTO steps (claim_id, message, at) VALUES (?, ?, ?)",
        (claim_id, request.message, at),
    )
    conn.commit()
    return Step(message=request.message, at=at)


@app.post("/api/claims/{claim_id}/decision", operation_id="decide_claim")
def decide_claim(claim_id: str, request: DecideRequest, conn: Database) -> Claim:
    """Approve, decline or refer an in-progress claim."""
    row = claim_row(conn, claim_id)
    if row["status"] != IN_PROGRESS:
        raise HTTPException(409, f"Claim {claim_id} is {row['status']}")
    payout = money(request.payout)
    if request.decision == "approve":
        if not 0 < payout <= money(row["amount_claimed"]):
            raise HTTPException(
                422,
                f"An approval pays between $0.01 and {dollars(row['amount_claimed'])}",
            )
    elif payout != 0:
        raise HTTPException(422, f"A {request.decision} pays $0.00")
    conn.execute(
        "INSERT INTO decisions VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            claim_id,
            request.decision,
            payout,
            request.calculation,
            request.reason,
            request.policy_section,
            now(),
        ),
    )
    conn.commit()
    limit = db.company()["payout_approval_limit"]
    status = AWAITING_SIGN_OFF if payout > limit else DECIDED
    set_status(conn, claim_id, status)
    return claim_model(conn, claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, request: SignOffRequest, conn: Database) -> Claim:
    """Sign off an approved payout over the approval limit."""
    row = claim_row(conn, claim_id)
    if row["status"] != AWAITING_SIGN_OFF:
        raise HTTPException(409, f"Claim {claim_id} is {row['status']}")
    handler = conn.execute(
        "SELECT * FROM handlers WHERE handler_id = ?", (request.handler_id,)
    ).fetchone()
    if handler is None:
        raise HTTPException(404, f"No handler {request.handler_id}")
    if not handler["can_approve_over_limit"]:
        raise HTTPException(403, f"{handler['name']} cannot approve over the limit")
    conn.execute(
        "INSERT INTO sign_offs VALUES (?, ?, ?)", (claim_id, request.handler_id, now())
    )
    conn.commit()
    set_status(conn, claim_id, DECIDED)
    return claim_model(conn, claim_id)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, request: PayRequest, conn: Database) -> Claim:
    """Pay an approved claim, once a handler has signed off if it is over the limit."""
    claim_row(conn, claim_id)
    decision = decision_of(conn, claim_id)
    if decision is None or decision.decision != "approve":
        raise HTTPException(409, f"Claim {claim_id} is not approved")
    amount = money(request.amount)
    if amount != decision.payout:
        raise HTTPException(409, f"Claim {claim_id} pays {dollars(decision.payout)}")
    if payment_of(conn, claim_id) is not None:
        raise HTTPException(409, f"Claim {claim_id} is already paid")
    signed_off = conn.execute(
        "SELECT 1 FROM sign_offs WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    limit = db.company()["payout_approval_limit"]
    if decision.payout > limit and signed_off is None:
        raise HTTPException(
            409, f"Payment of {dollars(amount)} needs a handler's sign-off"
        )
    conn.execute("INSERT INTO payments VALUES (?, ?, ?)", (claim_id, amount, now()))
    conn.commit()
    return claim_model(conn, claim_id)


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> PolicyWording:
    """Return the policy wording."""
    return PolicyWording(text=db.policy_wording())


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Instructions:
    """Return the agent's instructions."""
    return Instructions(text=INSTRUCTIONS.read_text(encoding="utf-8"))


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers(conn: Database) -> list[Handler]:
    """List the claims handlers."""
    rows = conn.execute("SELECT * FROM handlers ORDER BY handler_id").fetchall()
    return [Handler(**dict(row)) for row in rows]


@app.post("/api/reset", operation_id="reset_data")
def reset_data(conn: Database) -> ResetResponse:
    """Reseed the database with the business data."""
    db.reset(conn)
    return ResetResponse(claims=len(list_claims(conn)))
