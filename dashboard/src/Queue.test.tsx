import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { act } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { Queue } from "./Queue";
import { claim, stubFetch } from "./testSupport";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("lists the claims with counts and statuses", async () => {
  stubFetch([
    claim({ claim_id: "CLM-1001" }),
    claim({
      claim_id: "CLM-1002",
      customer_name: "Tom Becker",
      amount_claimed: 1250,
      status: "decided",
      decision: "approve",
    }),
  ]);
  render(<Queue />);

  expect(await screen.findByText("CLM-1001")).toBeDefined();
  expect(screen.getByText("Tom Becker")).toBeDefined();
  expect(screen.getByText("$1,250.00")).toBeDefined();
  expect(screen.getAllByText("Waiting").length).toBeGreaterThan(1);
  expect(screen.getAllByText("Decided").length).toBeGreaterThan(0);
  expect(screen.getByText("Approve")).toBeDefined();
  expect(
    within(screen.getByLabelText("Waiting claims")).getByText("1"),
  ).toBeDefined();
  expect(
    within(screen.getByLabelText("Decided claims")).getByText("1"),
  ).toBeDefined();
});

it("filters the queue by status", async () => {
  stubFetch([
    claim({ claim_id: "CLM-1001" }),
    claim({ claim_id: "CLM-1002", status: "decided", decision: "decline" }),
  ]);
  render(<Queue />);
  await screen.findByText("CLM-1001");

  fireEvent.change(screen.getByLabelText("Status"), {
    target: { value: "decided" },
  });

  expect(screen.queryByText("CLM-1001")).toBeNull();
  expect(screen.getByText("CLM-1002")).toBeDefined();
});

it("says when a status has no claims", async () => {
  stubFetch([claim({})]);
  render(<Queue />);
  await screen.findByText("CLM-1001");

  fireEvent.change(screen.getByLabelText("Status"), {
    target: { value: "decided" },
  });

  expect(screen.getByText("No claims with this status.")).toBeDefined();
});

it("polls the queue every three seconds", async () => {
  vi.useFakeTimers();
  const fetchMock = stubFetch([claim({})]);
  render(<Queue />);

  await act(async () => {
    await vi.advanceTimersByTimeAsync(0);
  });
  expect(fetchMock).toHaveBeenCalledTimes(1);

  await act(async () => {
    await vi.advanceTimersByTimeAsync(3000);
  });
  expect(fetchMock).toHaveBeenCalledTimes(2);
});
