import { describe, expect, it } from "vitest";
import type { TagInfo } from "./api";
import { companionSetpoint, formatValue, holdTo, toCsv, unitLabel } from "./format";

const tag = (t: Partial<TagInfo> & { tag: string }): TagInfo => ({
  description: "", units: null, range_lo: null, range_hi: null, instrument_class: null, role: "IND", loop: null, ...t,
});

describe("format", () => {
  it("labels units and values", () => {
    expect(unitLabel("degC")).toBe("°C");
    expect(unitLabel("-")).toBe("");
    expect(formatValue(1, tag({ tag: "A:X.MODE", role: "MODE" }))).toBe("AUTO");
    expect(formatValue(0, tag({ tag: "A:X.MODE", role: "MODE" }))).toBe("MAN");
    expect(formatValue(19879.2)).toBe("19,879");
    expect(formatValue(306.14)).toBe("306.1");
    expect(formatValue(null)).toBe("—");
  });

  it("finds the setpoint of a controller PV only", () => {
    const pv = tag({ tag: "A:TIC-1.PV", role: "PV", loop: "A:TIC-1" });
    const sp = tag({ tag: "A:TIC-1.SP", role: "SP", loop: "A:TIC-1" });
    const byName = new Map([pv, sp].map((t) => [t.tag, t]));
    expect(companionSetpoint(pv, byName)).toBe(sp);
    expect(companionSetpoint(sp, byName)).toBeUndefined();
    expect(companionSetpoint(tag({ tag: "A:TI-1" }), byName)).toBeUndefined();
  });

  it("writes long-format CSV with UTC timestamps and quality names", () => {
    const csv = toCsv([{ tag: "A:TI-1", points: [[0, 1.5, 0], [60_000, null, 2]] }]);
    expect(csv).toBe("timestamp,tag,value,quality\n1970-01-01T00:00:00.000Z,A:TI-1,1.5,good\n1970-01-01T00:01:00.000Z,A:TI-1,,bad\n");
  });
});

describe("holdTo", () => {
  it("holds the last value to the window end", () => {
    expect(holdTo([[0, 1, 0]], 10)).toEqual([[0, 1, 0], [10, 1, 0]]);
    expect(holdTo([[0, 1, 0], [10, 2, 0]], 10)).toHaveLength(2);
    expect(holdTo([], 10)).toEqual([]);
  });
});
