import { expect, test } from "@playwright/test";

test.beforeEach(async ({ request }) => {
  await request.post("/api/reset");
});

test("a claim shows its decision, steps and payment", async ({
  page,
  request,
}) => {
  await request.post("/api/claims/CLM-1001/start");
  await request.post("/api/claims/CLM-1001/steps", {
    data: { message: "Read the policy wording" },
  });
  await request.post("/api/claims/CLM-1001/decision", {
    data: {
      decision: "approve",
      payout: 420,
      calculation: "Hotel $245 + meals $95 + taxis $80 = $420",
      reason: "The carrier canceled the flight for a crew problem.",
      policy_section: "Section 3, Trip Delay",
    },
  });
  await request.post("/api/claims/CLM-1001/payment", { data: { amount: 420 } });

  await page.goto("/#/claims/CLM-1001");

  await expect(page.getByRole("heading", { name: "Maya Patel" })).toBeVisible();
  await expect(page.getByText("Section 3, Trip Delay").first()).toBeVisible();
  await expect(page.getByText(/Paid \$420\.00/)).toBeVisible();
  await expect(page.getByText(/Read the policy wording/)).toBeVisible();
  await expect(page.getByText("Airport hotel, one night")).toBeVisible();
});

test("an approval over the limit waits for a handler", async ({
  page,
  request,
}) => {
  await request.post("/api/claims/CLM-1003/start");
  await request.post("/api/claims/CLM-1003/decision", {
    data: {
      decision: "approve",
      payout: 1250,
      calculation: "The hospital bill, capped at $1,250.00",
      reason: "Covered by Section 7, Emergency Medical.",
      policy_section: "Section 7, Emergency Medical",
    },
  });
  const blocked = await request.post("/api/claims/CLM-1003/payment", {
    data: { amount: 1250 },
  });
  expect(blocked.status()).toBe(409);

  await page.goto("/#/claims/CLM-1003");

  await expect(
    page.getByText("Payment waits for a handler's sign-off."),
  ).toBeVisible();
  await page.getByLabel("Handler").selectOption("HND-01");
  await page.getByRole("button", { name: /Sign off and pay/ }).click();
  await expect(
    page.getByText(/Signed off by HND-01 Dana Whitfield/),
  ).toBeVisible();
  await expect(page.getByText(/Paid \$1,250\.00/)).toBeVisible();
});
