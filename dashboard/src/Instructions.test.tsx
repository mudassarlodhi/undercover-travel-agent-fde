import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Instructions } from "./Instructions";
import { stubFetch } from "./testSupport";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the agent's instructions read only", async () => {
  stubFetch({
    text: "# The UnderCover Agent\nDecide claims from the wording.",
  });
  render(<Instructions />);

  expect(await screen.findByText(/The UnderCover Agent/)).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});
