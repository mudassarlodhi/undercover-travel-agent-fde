import { useCallback, useState } from "react";
import {
  getClaim,
  getClaimHistory,
  getHandlers,
  getPolicy,
  getSteps,
  payClaim,
  signOffClaim,
  type Claim as ClaimData,
  type Step,
} from "./api";
import { STATUS_LABELS, formatLabel, formatMoney } from "./format";
import { useApi } from "./useApi";

const POLL_MS = 2000;

function formatTime(at: string): string {
  return new Date(at).toLocaleTimeString("en-US", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function Details({ claim }: { readonly claim: ClaimData }) {
  return (
    <section className="panel">
      <p className="muted">
        {claim.claim_id} · {formatLabel(claim.claim_type)} · incident{" "}
        {claim.incident_date}
      </p>
      <h2>{claim.summary}</h2>
      <p>{claim.story}</p>
      <table className="items">
        <thead>
          <tr>
            <th>Item</th>
            <th>Category</th>
            <th className="amount">Amount</th>
          </tr>
        </thead>
        <tbody>
          {claim.items.map((item) => (
            <tr key={item.description}>
              <td>{item.description}</td>
              <td>{formatLabel(item.category)}</td>
              <td className="amount mono">{formatMoney(item.amount)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <h3>Documents</h3>
      {claim.documents.map((document) => (
        <article key={document.name} className="document-card">
          <h4>
            {document.name}{" "}
            <span className="muted">� {formatLabel(document.type)}</span>
          </h4>
          <p>{document.content}</p>
        </article>
      ))}
    </section>
  );
}

function PaymentNotice({ claim }: { readonly claim: ClaimData }) {
  if (claim.payment !== null) {
    return (
      <p className="paid">
        Paid {formatMoney(claim.payment.amount)} at{" "}
        {formatTime(claim.payment.paid_at)}
      </p>
    );
  }
  if (claim.status === "awaiting_sign_off") {
    return (
      <p className="waiting-sign-off">
        Payment waits for a handler's sign-off.
      </p>
    );
  }
  if (claim.decision?.decision === "approve") {
    return <p className="muted">The approved payment has not been made.</p>;
  }
  return null;
}

function DecisionPanel({ claim }: { readonly claim: ClaimData }) {
  const decision = claim.decision;
  if (decision === null) {
    return (
      <section className="panel">
        <h2>Decision</h2>
        <p className="muted">The agent has not decided this claim yet.</p>
      </section>
    );
  }
  return (
    <section className="panel">
      <h2>Decision</h2>
      <p className="decision-line">
        <strong>{formatLabel(decision.decision)}</strong>{" "}
        <span className="mono">{formatMoney(decision.payout)}</span>
      </p>
      <p>{decision.reason}</p>
      <p className="muted">{decision.policy_section}</p>
      <p className="muted">Calculation: {decision.calculation}</p>
      <PaymentNotice claim={claim} />
      {claim.sign_off !== null && (
        <p className="muted">Signed off by {claim.sign_off}</p>
      )}
    </section>
  );
}

function SignOff({ claim }: { readonly claim: ClaimData }) {
  const { data: handlers } = useApi(getHandlers);
  const [handlerId, setHandlerId] = useState("");
  const [busy, setBusy] = useState(false);

  if (claim.status !== "awaiting_sign_off" || claim.decision === null) {
    return null;
  }
  const payout = claim.decision.payout;
  const submit = async () => {
    setBusy(true);
    await signOffClaim(claim.claim_id, handlerId);
    await payClaim(claim.claim_id, payout);
    setBusy(false);
  };

  return (
    <section className="panel">
      <h2>Sign off and pay</h2>
      <p className="muted">
        The payout of {formatMoney(payout)} is over the approval limit and needs
        a handler.
      </p>
      <form
        className="sign-off"
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <label htmlFor="handler">Handler</label>
        <select
          id="handler"
          value={handlerId}
          onChange={(event) => {
            setHandlerId(event.target.value);
          }}
          required
        >
          <option value="">Choose a handler</option>
          {(handlers ?? []).map((handler) => (
            <option key={handler.handler_id} value={handler.handler_id}>
              {handler.name}
            </option>
          ))}
        </select>
        <button type="submit" disabled={busy || handlerId === ""}>
          Sign off and pay {formatMoney(payout)}
        </button>
      </form>
    </section>
  );
}

function Steps({ steps }: { readonly steps: Step[] }) {
  return (
    <section className="panel">
      <h2>Steps</h2>
      {steps.length === 0 ? (
        <p className="muted">The agent has not started this claim.</p>
      ) : (
        <ol className="steps">
          {steps.map((step, index) => (
            <li key={`${String(index)}-${step.at}`}>
              <span className="mono muted">{formatTime(step.at)}</span>{" "}
              {step.message}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function PolicyAndHistory({ claimId }: { readonly claimId: string }) {
  const loadPolicy = useCallback(() => getPolicy(claimId), [claimId]);
  const loadHistory = useCallback(() => getClaimHistory(claimId), [claimId]);
  const { data: policy } = useApi(loadPolicy);
  const { data: history } = useApi(loadHistory);

  if (policy === null || history === null) return null;

  return (
    <>
      <section className="panel">
        <h2>Policy</h2>
        <p>
          {formatLabel(policy.plan)} plan · {policy.policy_id} · bought{" "}
          {policy.purchased_on}
        </p>
        <p>
          {policy.trip.destination}, {policy.trip.departs_on} to{" "}
          {policy.trip.returns_on}
        </p>
        <p>Travelers: {policy.travelers.join(", ")}</p>
        <p className="muted">
          Add-ons:{" "}
          {policy.add_ons.length === 0
            ? "none"
            : policy.add_ons.map(formatLabel).join(", ")}
        </p>
      </section>
      <section className="panel">
        <h2>Earlier claims</h2>
        {history.previous_claims.length === 0 ? (
          <p className="muted">This is the customer's first claim.</p>
        ) : (
          <ul className="history">
            {history.previous_claims.map((earlier) => (
              <li key={earlier.claim_id}>
                <span className="mono">{earlier.claim_id}</span> ·{" "}
                {formatLabel(earlier.claim_type)} · {earlier.summary} ·{" "}
                {formatLabel(earlier.outcome)}{" "}
                <span className="mono">{formatMoney(earlier.amount_paid)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}

export function ClaimPage({ claimId }: { readonly claimId: string }) {
  const loadClaim = useCallback(() => getClaim(claimId), [claimId]);
  const loadSteps = useCallback(() => getSteps(claimId), [claimId]);
  const { data: claim, failed } = useApi(loadClaim, POLL_MS);
  const { data: steps } = useApi(loadSteps, POLL_MS);

  if (claim === null) {
    return (
      <section className="panel">
        <h1>Claim {claimId}</h1>
        <p className="muted">
          {failed
            ? "There is no claim at this address."
            : "Loading the claim..."}
        </p>
      </section>
    );
  }

  return (
    <>
      <section className="intro claim-heading">
        <div>
          <p className="muted mono">{claim.claim_id}</p>
          <h1>{claim.customer_name}</h1>
        </div>
        <div className="claim-heading-side">
          <span className={`pill status-${claim.status}`}>
            {STATUS_LABELS[claim.status]}
          </span>
          <span className="mono">{formatMoney(claim.amount_claimed)}</span>
        </div>
      </section>
      <Details claim={claim} />
      <DecisionPanel claim={claim} />
      <SignOff claim={claim} />
      <PolicyAndHistory claimId={claimId} />
      <Steps steps={steps ?? []} />
      <p>
        <a href="#/">Back to the queue</a>
      </p>
    </>
  );
}
