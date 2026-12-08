import { describe, expect, it } from "vitest";
import { formatUtc, fromInputValue, tickLabel, toInputValue, windowStart } from "./time";

const END = Date.parse("2026-03-31T12:00:00Z");

describe("windowStart", () => {
  it("goes back fixed spans", () => {
    expect(END - windowStart(END, 90, "minutes")).toBe(90 * 60_000);
    expect(END - windowStart(END, 12, "hours")).toBe(12 * 3_600_000);
    expect(END - windowStart(END, 2, "weeks")).toBe(14 * 86_400_000);
  });
  it("goes back months and years by calendar", () => {
    expect(new Date(windowStart(END, 1, "months")).toISOString()).toBe("2026-03-03T12:00:00.000Z"); // Feb 31 rolls over
    expect(new Date(windowStart(END, 2, "years")).toISOString()).toBe("2024-03-31T12:00:00.000Z");
  });
  it("treats counts below one as one", () => {
    expect(windowStart(END, 0, "hours")).toBe(END - 3_600_000);
  });
});

describe("UTC formatting", () => {
  it("formats and round-trips datetime-local values as UTC", () => {
    expect(formatUtc(END)).toBe("2026-03-31 12:00:00");
    expect(toInputValue(END)).toBe("2026-03-31T12:00");
    expect(fromInputValue(toInputValue(END))).toBe(END);
    expect(fromInputValue("")).toBeNaN();
  });
});

describe("tickLabel", () => {
  it("shows as much of the date as the window needs, in 24 h UTC", () => {
    expect(tickLabel(END, 12 * 3_600_000)).toBe("12:00");
    expect(tickLabel(END, 3 * 86_400_000)).toBe("03-31 12:00");
    expect(tickLabel(END, 90 * 86_400_000)).toBe("2026-03-31");
  });
});
