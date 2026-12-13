import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { claim, claimDetail, stubFetch, stubRoutes } from "./testSupport";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

it("shows the queue at the home page", async () => {
  stubFetch([claim({})]);
  render(<App />);
  expect(await screen.findByText("Claims queue")).toBeDefined();
  expect(screen.getByText("CLM-1001")).toBeDefined();
});

it("shows the instructions page", async () => {
  window.location.hash = "#/instructions";
  stubFetch({ text: "Decide claims from the wording." });
  render(<App />);
  expect(
    await screen.findByText("Decide claims from the wording."),
  ).toBeDefined();
});

it("shows a claim page", async () => {
  window.location.hash = "#/claims/CLM-1001";
  stubRoutes({ "GET /api/claims/CLM-1001": claimDetail() });
  render(<App />);
  expect(await screen.findByText("Maya Patel")).toBeDefined();
});

it("shows a message for an unknown page", () => {
  window.location.hash = "#/nowhere";
  stubFetch({});
  render(<App />);
  expect(screen.getByText("Not found")).toBeDefined();
});
