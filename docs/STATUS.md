# Status

The pilot: a backend, a dashboard for handlers and the UnderCover Agent. The agent's harness, durable state and the later builds are not started.

- `backend/`: FastAPI on SQLite, seeded from `data/` on first start into `backend/undercover.db`. It never reads `data/evals/`, `data/security/` or the claims manual. It serves the queue, one claim, the policy, the customer's earlier claims, the steps, the policy wording, the agent's instructions and the handlers, and records starts, steps, decisions, sign-offs and payments.
- `agent/`: the UnderCover Agent. It reads the claim, policy, history and wording through the backend, decides, and pays, and it logs each step. Its instructions come from `backend/instructions.md`.
- `dashboard/`: the queue at `#/` with counts, a status filter and live updates every three seconds, the claim page at `#/claims/CLM-1001` with the claim in full, the decision, the steps and the sign-off, and the agent's instructions at `#/instructions`.
- `e2e/`: Playwright tests of the queue, a claim with its decision and steps, the sign-off and the instructions page.

## Running it

- `npm run dev` starts the backend on port 8000 and the dashboard on port 5173.
- `npm run seed` (`uv run -m backend.seed`) deletes `backend/undercover.db` and rebuilds it from `data/`.
- `uv run -m agent CLM-1001` works one claim with the model in `MODEL_NAME`, or `openai/gpt-6-luna` when it's not set. The backend must be running.
- `uv run -m agent` works every waiting claim in queue order.
- `npm run check` runs every check: ruff, pyright, pytest, ESLint, Prettier, tsc, vitest and Playwright.
- `POST /api/reset` empties the database and loads the business data again, without restarting the backend.

## How it works

- A claim is `waiting`, `in_progress`, `waiting for sign-off` or `decided`.
- An approval over $1,000 from `company.json` puts the claim in `waiting for sign-off`. Paying it is refused until a handler signs off, which the claim page does for the approved payout.
- The agent pays approved claims itself and is told when the payment is refused.
- The agent's instructions are served by the backend, so the dashboard shows exactly what the agent follows.

## A run

On December 9, `uv run -m agent` worked all 25 claims: 15 approvals, 6 declines and 4 referrals. Three approvals were over $1,000 and waited for sign-off; the rest were paid by the agent. `POST /api/reset` puts the queue back as it was.
