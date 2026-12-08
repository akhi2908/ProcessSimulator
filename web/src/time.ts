// Time windows and UTC formatting. The plant runs on simulated UTC time, so everything shown is UTC.

export const SPAN_UNITS = ["minutes", "hours", "days", "weeks", "months", "years"] as const;
export type SpanUnit = (typeof SPAN_UNITS)[number];

const MINUTE = 60_000;
const FIXED_MS: Record<Exclude<SpanUnit, "months" | "years">, number> = {
  minutes: MINUTE,
  hours: 60 * MINUTE,
  days: 1440 * MINUTE,
  weeks: 7 * 1440 * MINUTE,
};

/** Start of the window "last `count` `unit`" ending at `end`; months and years go back by calendar. */
export function windowStart(end: number, count: number, unit: SpanUnit): number {
  const n = Math.max(1, Math.floor(count));
  if (unit === "months" || unit === "years") {
    const d = new Date(end);
    if (unit === "months") d.setUTCMonth(d.getUTCMonth() - n);
    else d.setUTCFullYear(d.getUTCFullYear() - n);
    return d.getTime();
  }
  return end - n * FIXED_MS[unit];
}

const pad = (n: number): string => String(n).padStart(2, "0");

/** "2026-12-08 17:53:20" (UTC). */
export function formatUtc(ms: number, withSeconds = true): string {
  const d = new Date(ms);
  const date = `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`;
  const time = `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}` + (withSeconds ? `:${pad(d.getUTCSeconds())}` : "");
  return `${date} ${time}`;
}

/** Value for <input type="datetime-local">, read as UTC. */
export function toInputValue(ms: number): string {
  return formatUtc(ms, false).replace(" ", "T");
}

/** Parse a datetime-local value as UTC; NaN when empty or invalid. */
export function fromInputValue(value: string): number {
  return value ? Date.parse(`${value}:00Z`) : Number.NaN;
}

/** Axis label for a time tick, as fine as the window needs: "17:53", "12-08 17:53" or "2026-12-08". */
export function tickLabel(ms: number, spanMs: number): string {
  const full = formatUtc(ms, false);
  if (spanMs <= 36 * 3_600_000) return full.slice(11);
  if (spanMs <= 10 * 86_400_000) return full.slice(5);
  return full.slice(0, 10);
}
