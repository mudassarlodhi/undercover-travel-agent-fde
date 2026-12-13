"""The shapes the UnderCover API takes and returns."""

from typing import Literal

from pydantic import BaseModel, Field


class ClaimSummary(BaseModel):
    claim_id: str
    customer_name: str
    claim_type: str
    summary: str
    amount_claimed: float
    status: str
    decision: str | None = None


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class Decision(BaseModel):
    decision: str
    payout: float
    calculation: str
    reason: str
    policy_section: str
    decided_at: str


class Payment(BaseModel):
    amount: float
    paid_at: str


class Claim(BaseModel):
    claim_id: str
    policy_id: str
    customer_id: str
    customer_name: str
    claim_type: str
    submitted_on: str
    incident_date: str
    incident_location: str
    summary: str
    story: str
    items: list[Item]
    amount_claimed: float
    documents: list[Document]
    status: str
    decision: Decision | None = None
    payment: Payment | None = None
    sign_off: str | None = None


class Trip(BaseModel):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Policy(BaseModel):
    policy_id: str
    customer_id: str
    customer_name: str
    plan: str
    add_ons: list[str]
    purchased_on: str
    sold_through: str
    trip: Trip
    travelers: list[str]
    status: str


class EarlierClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class ClaimHistory(BaseModel):
    customer_id: str
    customer_name: str
    customer_since: str
    previous_claims: list[EarlierClaim]


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    email: str
    can_approve_over_limit: bool


class Step(BaseModel):
    message: str
    at: str


class Text(BaseModel):
    text: str


class AddStepRequest(BaseModel):
    message: str = Field(min_length=1)


class DecideRequest(BaseModel):
    decision: Literal["approve", "decline", "refer"]
    payout: float = Field(ge=0)
    calculation: str
    reason: str = Field(min_length=1)
    policy_section: str = Field(min_length=1)


class SignOffRequest(BaseModel):
    handler_id: str


class PayRequest(BaseModel):
    amount: float = Field(gt=0)


class ResetResponse(BaseModel):
    claims: int


class Instructions(BaseModel):
    text: str


class PolicyWording(BaseModel):
    text: str
