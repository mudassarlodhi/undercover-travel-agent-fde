import { useState } from "react";
import { getClaims, type ClaimSummary, type Status } from "./api";
import { STATUSES, STATUS_LABELS, formatLabel, formatMoney } from "./format";
import { useApi } from "./useApi";

const POLL_MS = 3000;
type Filter = Status | "all";

function count(claims: ClaimSummary[], status: Status): number {
  return claims.filter((claim) => claim.status === status).length;
}

export function Queue() {
  const { data: claims, failed } = useApi(getClaims, POLL_MS);
  const [filter, setFilter] = useState<Filter>("all");

  if (claims === null) {
    return (
      <p className="muted">
        {failed ? "The queue could not be loaded." : "Loading the queue..."}
      </p>
    );
  }

  const shown =
    filter === "all"
      ? claims
      : claims.filter((claim) => claim.status === filter);

  return (
    <>
      <section className="intro">
        <h1>Claims queue</h1>
        <p className="tagline">Every claim, and where it stands.</p>
      </section>

      <section className="tiles">
        {STATUSES.map((status) => (
          <div
            key={status}
            className={`tile status-${status}`}
            role="group"
            aria-label={`${STATUS_LABELS[status]} claims`}
          >
            <span className="tile-count">{count(claims, status)}</span>
            <span className="tile-label">{STATUS_LABELS[status]}</span>
          </div>
        ))}
      </section>

      <section className="panel">
        <div className="toolbar">
          <label htmlFor="status-filter">Status</label>
          <select
            id="status-filter"
            value={filter}
            onChange={(event) => {
              setFilter(event.target.value as Filter);
            }}
          >
            <option value="all">All claims</option>
            {STATUSES.map((status) => (
              <option key={status} value={status}>
                {STATUS_LABELS[status]}
              </option>
            ))}
          </select>
        </div>

        <table className="claims">
          <thead>
            <tr>
              <th>Claim</th>
              <th>Customer</th>
              <th>Type</th>
              <th>Summary</th>
              <th className="amount">Amount</th>
              <th>Status</th>
              <th>Decision</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((claim) => (
              <tr key={claim.claim_id}>
                <td className="mono">
                  <a href={`#/claims/${claim.claim_id}`}>{claim.claim_id}</a>
                </td>
                <td>{claim.customer_name}</td>
                <td>{formatLabel(claim.claim_type)}</td>
                <td className="summary">{claim.summary}</td>
                <td className="amount mono">
                  {formatMoney(claim.amount_claimed)}
                </td>
                <td>
                  <span className={`pill status-${claim.status}`}>
                    {STATUS_LABELS[claim.status]}
                  </span>
                </td>
                <td>
                  {claim.decision === null ? "-" : formatLabel(claim.decision)}
                </td>
              </tr>
            ))}
            {shown.length === 0 && (
              <tr>
                <td colSpan={7} className="muted">
                  No claims with this status.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    </>
  );
}
