export type Status =
  "waiting" | "in_progress" | "awaiting_sign_off" | "decided";

export type DecisionKind = "approve" | "decline" | "refer";

export interface ClaimSummary {
  claim_id: string;
  customer_name: string;
  claim_type: string;
  summary: string;
  amount_claimed: number;
  status: Status;
  decision: DecisionKind | null;
}

export interface Item {
  description: string;
  category: string;
  amount: number;
}

export interface ClaimDocument {
  name: string;
  type: string;
  content: string;
}

export interface Decision {
  decision: DecisionKind;
  payout: number;
  calculation: string;
  reason: string;
  policy_section: string;
  decided_at: string;
}

export interface Payment {
  amount: number;
  paid_at: string;
}

export interface Claim {
  claim_id: string;
  policy_id: string;
  customer_id: string;
  customer_name: string;
  claim_type: string;
  submitted_on: string;
  incident_date: string;
  incident_location: string;
  summary: string;
  story: string;
  items: Item[];
  amount_claimed: number;
  documents: ClaimDocument[];
  status: Status;
  decision: Decision | null;
  payment: Payment | null;
  sign_off: string | null;
}

export interface Trip {
  destination: string;
  departs_on: string;
  returns_on: string;
  trip_cost: number;
}

export interface Policy {
  policy_id: string;
  customer_id: string;
  customer_name: string;
  plan: string;
  add_ons: string[];
  purchased_on: string;
  sold_through: string;
  trip: Trip;
  travelers: string[];
  status: string;
}

export interface EarlierClaim {
  claim_id: string;
  filed_on: string;
  incident_date: string;
  claim_type: string;
  summary: string;
  outcome: string;
  amount_paid: number;
}

export interface ClaimHistory {
  customer_id: string;
  customer_name: string;
  customer_since: string;
  previous_claims: EarlierClaim[];
}

export interface Step {
  message: string;
  at: string;
}

export interface Handler {
  handler_id: string;
  name: string;
  role: string;
  email: string;
  can_approve_over_limit: boolean;
}

export interface Text {
  text: string;
}

async function check<T>(response: Response, path: string): Promise<T> {
  if (!response.ok) {
    throw new Error(`${path} returned ${String(response.status)}`);
  }
  return (await response.json()) as T;
}

async function getJson<T>(path: string): Promise<T> {
  return check<T>(await fetch(`/api${path}`), path);
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  return check<T>(response, path);
}

export function getClaims(): Promise<ClaimSummary[]> {
  return getJson<ClaimSummary[]>("/claims");
}

export function getClaim(claimId: string): Promise<Claim> {
  return getJson<Claim>(`/claims/${claimId}`);
}

export function getPolicy(claimId: string): Promise<Policy> {
  return getJson<Policy>(`/claims/${claimId}/policy`);
}

export function getClaimHistory(claimId: string): Promise<ClaimHistory> {
  return getJson<ClaimHistory>(`/claims/${claimId}/history`);
}

export function getSteps(claimId: string): Promise<Step[]> {
  return getJson<Step[]>(`/claims/${claimId}/steps`);
}

export function getHandlers(): Promise<Handler[]> {
  return getJson<Handler[]>("/handlers");
}

export function getInstructions(): Promise<Text> {
  return getJson<Text>("/instructions");
}

export function signOffClaim(
  claimId: string,
  handlerId: string,
): Promise<Claim> {
  return postJson<Claim>(`/claims/${claimId}/sign-off`, {
    handler_id: handlerId,
  });
}

export function payClaim(claimId: string, amount: number): Promise<Claim> {
  return postJson<Claim>(`/claims/${claimId}/payment`, { amount });
}
