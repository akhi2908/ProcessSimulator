import type { Point, Series, TagInfo } from "./api";

const UNIT_LABELS: Record<string, string> = { degC: "°C" };

/** Engineering units for display ("degC" → "°C"; "-" and empty → ""). */
export function unitLabel(units: string | null): string {
  if (!units || units === "-") return "";
  return UNIT_LABELS[units] ?? units;
}

export const QUALITY = ["good", "uncertain", "bad"] as const;

export function qualityLabel(q: number): string {
  return QUALITY[q] ?? "unknown";
}

/** A value as shown: MODE tags as MAN/AUTO, others with sensible precision. */
export function formatValue(value: number | null, tag?: TagInfo): string {
  if (value === null || Number.isNaN(value)) return "—";
  if (tag?.role === "MODE") return value >= 0.5 ? "AUTO" : "MAN";
  const a = Math.abs(value);
  const digits = a >= 1000 ? 0 : a >= 100 ? 1 : 2;
  return value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

/** The unit prefix of a site tag: "AMM:TI-312" → "AMM". */
export function unitOf(tag: string): string {
  return tag.split(":", 1)[0];
}

/** The setpoint drawn with a controller's PV: "AMM:TIC-301.PV" → "AMM:TIC-301.SP", when that tag exists. */
export function companionSetpoint(tag: TagInfo, byName: ReadonlyMap<string, TagInfo>): TagInfo | undefined {
  if (tag.role !== "PV" || !tag.loop) return undefined;
  const sp = byName.get(`${tag.loop}.SP`);
  return sp?.role === "SP" ? sp : undefined;
}

/** Hold the last value to `end`, as a compressed historian stores a point only when the value changes. */
export function holdTo(points: Point[], end: number): Point[] {
  const last = points[points.length - 1];
  return last && last[0] < end ? [...points, [end, last[1], last[2]]] : points;
}

/** Long-format CSV of the shown series: timestamp (ISO, UTC), tag, value, quality. */
export function toCsv(series: Series[]): string {
  const rows = ["timestamp,tag,value,quality"];
  for (const s of series) {
    for (const [t, v, q] of s.points as Point[]) {
      rows.push(`${new Date(t).toISOString()},${s.tag},${v ?? ""},${qualityLabel(q)}`);
    }
  }
  return rows.join("\n") + "\n";
}
