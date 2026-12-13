import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { act } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { ClaimPage } from "./Claim";
import {
  HANDLERS,
  requestUrl,
  HISTORY,
  POLICY,
  claimDetail,
  stubRoutes,
} from "./testSupport";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function routes(getClaim: () => ReturnType<typeof claimDetail>) {
  return {
    "GET /api/claims/CLM-1001": getClaim,
    "GET /api/claims/CLM-1001/policy": POLICY,
    "GET /api/claims/CLM-1001/history": HISTORY,
    "GET /api/claims/CLM-1001/steps": [
      { message: "Called get_claim with {}", at: "2026-06-25T10:00:00+00:00" },
    ],
    "GET /api/handlers": HANDLERS,
  };
}

it("shows the claim, its policy, earlier claims and steps", async () => {
  stubRoutes(routes(() => claimDetail()));
  render(<ClaimPage claimId="CLM-1001" />);

  expect(
    await screen.findByText(
      "My flight home from Rome was canceled by the airline.",
    ),
  ).toBeDefined();
  expect(screen.getByText("Airport hotel, one night")).toBeDefined();
  expect(screen.getByText(/One night. Total paid: \$245.00./)).toBeDefined();
  expect(await screen.findByText(/Premium plan/)).toBeDefined();
  expect(await screen.findByText(/CLM-0412/)).toBeDefined();
  expect(await screen.findByText(/Called get_claim/)).toBeDefined();
  expect(
    screen.getByText("The agent has not decided this claim yet."),
  ).toBeDefined();
});

it("shows an approved, paid decision", async () => {
  stubRoutes(
    routes(() =>
      claimDetail({
        status: "decided",
        decision: {
          decision: "approve",
          payout: 420,
          calculation: "Hotel $245 + meals $95 + taxis $80 = $420",
          reason: "Covered by Section 3, Trip Delay.",
          policy_section: "Section 3, Trip Delay",
          decided_at: "2026-06-25T10:00:00+00:00",
        },
        payment: { amount: 420, paid_at: "2026-06-25T10:01:00+00:00" },
      }),
    ),
  );
  render(<ClaimPage claimId="CLM-1001" />);

  expect(
    await screen.findByText("Covered by Section 3, Trip Delay."),
  ).toBeDefined();
  expect(screen.getByText(/Paid \$420.00/)).toBeDefined();
  expect(screen.queryByText("Sign off and pay")).toBeNull();
});

it("shows a decline without a payment notice", async () => {
  stubRoutes(
    routes(() =>
      claimDetail({
        status: "decided",
        decision: {
          decision: "decline",
          payout: 0,
          calculation: "$0 payable",
          reason: "Excluded under Section 9.",
          policy_section: "Section 9, General exclusions",
          decided_at: "2026-06-25T10:00:00+00:00",
        },
      }),
    ),
  );
  render(<ClaimPage claimId="CLM-1001" />);

  expect(await screen.findByText("Excluded under Section 9.")).toBeDefined();
  expect(
    screen.queryByText("Payment waits for a handler's sign-off."),
  ).toBeNull();
  expect(screen.queryByText(/Paid \$/)).toBeNull();
});

it("signs off and pays an approval over the limit", async () => {
  vi.useFakeTimers();
  let signed = false;
  const approved = claimDetail({
    claim_id: "CLM-1001",
    status: "awaiting_sign_off",
    decision: {
      decision: "approve",
      payout: 1250,
      calculation: "Eligible $1,250",
      reason: "Covered by Section 3, Trip Delay.",
      policy_section: "Section 3, Trip Delay",
      decided_at: "2026-06-25T10:00:00+00:00",
    },
  });
  const paid = claimDetail({
    status: "decided",
    decision: approved.decision,
    payment: { amount: 1250, paid_at: "2026-06-25T10:05:00+00:00" },
    sign_off: "HND-01 Dana Whitfield",
  });
  const fetchMock = stubRoutes({
    ...routes(() => (signed ? paid : approved)),
    "POST /api/claims/CLM-1001/sign-off": () => {
      signed = true;
      return paid;
    },
    "POST /api/claims/CLM-1001/payment": paid,
  });
  render(<ClaimPage claimId="CLM-1001" />);

  await act(async () => {
    await vi.advanceTimersByTimeAsync(0);
  });
  expect(
    screen.getByText("Payment waits for a handler's sign-off."),
  ).toBeDefined();

  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(screen.getByRole("button", { name: /Sign off and pay/ }));
  await act(async () => {
    await vi.advanceTimersByTimeAsync(0);
  });

  const calls = fetchMock.mock.calls.map(
    ([input, init]) =>
      `${init?.method ?? "GET"} ${new URL(requestUrl(input), "http://localhost").pathname}`,
  );
  const signOff = calls.indexOf("POST /api/claims/CLM-1001/sign-off");
  const payment = calls.indexOf("POST /api/claims/CLM-1001/payment");
  expect(signOff).toBeGreaterThan(-1);
  expect(payment).toBeGreaterThan(signOff);
  const bodies = fetchMock.mock.calls
    .filter(([, init]) => init?.method === "POST")
    .map(([, init]) => JSON.parse(init?.body as string) as unknown);
  expect(bodies).toEqual([{ handler_id: "HND-01" }, { amount: 1250 }]);

  await act(async () => {
    await vi.advanceTimersByTimeAsync(2000);
  });
  expect(screen.getByText(/Signed off by HND-01 Dana Whitfield/)).toBeDefined();
  expect(screen.getByText(/Paid \$1,250.00/)).toBeDefined();
});

it("says when there is no claim", async () => {
  stubRoutes({
    "GET /api/claims/CLM-9999": new Response("", { status: 404 }),
    "GET /api/claims/CLM-9999/steps": new Response("", { status: 404 }),
  });
  render(<ClaimPage claimId="CLM-9999" />);
  expect(
    await screen.findByText("There is no claim at this address."),
  ).toBeDefined();
});
