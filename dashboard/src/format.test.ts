import { expect, it } from "vitest";
import { STATUS_LABELS, formatLabel, formatMoney } from "./format";

it("formats money in US dollars", () => {
  expect(formatMoney(420)).toBe("$420.00");
  expect(formatMoney(1250)).toBe("$1,250.00");
});

it("formats labels in plain words", () => {
  expect(formatLabel("trip_delay")).toBe("Trip delay");
  expect(formatLabel("approve")).toBe("Approve");
  expect(STATUS_LABELS.awaiting_sign_off).toBe("Waiting for sign-off");
});
