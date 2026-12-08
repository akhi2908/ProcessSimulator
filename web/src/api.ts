// Client for plantsim.api (PlantSimCore/plantsim/api.py). Times are UTC epoch milliseconds.

export type Role = "PV" | "SP" | "OP" | "MODE" | "IND";

export interface UnitInfo {
  prefix: string;
  title: string;
  has_layouts: boolean;
}

export interface SiteInfo {
  name: string;
  phase: string | null; // null: a replayed store; backfill, catchup or live: a live site
  now: number;
  start: number;
  units: UnitInfo[];
}

export interface TagInfo {
  tag: string;
  description: string;
  units: string | null;
  range_lo: number | null;
  range_hi: number | null;
  instrument_class: string | null;
  role: Role;
  loop: string | null;
}

export interface LatestValue {
  tag: string;
  value: number | null;
  quality: number; // 0 good, 1 uncertain, 2 bad
  timestamp: number;
}

export type Point = [time: number, value: number | null, quality: number];

export interface Series {
  tag: string;
  points: Point[];
}

export interface EventRow {
  timestamp: number;
  tag: string;
  previous: number | null;
  value: number | null;
}

export interface JournalRow extends EventRow {
  user: string;
  note: string;
}

export interface CommandRow {
  id: number;
  submitted_at: string;
  tag: string;
  value: number;
  user: string;
  note: string;
  status: "pending" | "applied" | "rejected";
  reason: string | null;
  handled_at: number | null;
}

type Params = Record<string, string | number | undefined>;

function url(path: string, params: Params = {}): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined) q.set(k, String(v));
  const s = q.toString();
  return s ? `${path}?${s}` : path;
}

async function getJson<T>(path: string, params?: Params): Promise<T> {
  const r = await fetch(url(path, params));
  if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`);
  return (await r.json()) as T;
}

async function getText(path: string): Promise<string> {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.text();
}

export const api = {
  site: () => getJson<SiteInfo>("/api/site"),
  tags: () => getJson<TagInfo[]>("/api/tags"),
  latest: () => getJson<LatestValue[]>("/api/latest"),
  query: (tag: string, start: number, end: number, maxPoints = 1500) =>
    getJson<Series>("/api/query", { tag, start, end, max_points: maxPoints }),
  events: (start: number, end: number) => getJson<EventRow[]>("/api/events", { start, end }),
  journal: (start?: number, end?: number) => getJson<JournalRow[]>("/api/journal", { start, end }),
  commands: () => getJson<CommandRow[]>("/api/commands"),
  pidUrl: (prefix: string, stamp: number) => url(`/api/units/${prefix}/pid`, { t: stamp }),
  dcs: (prefix: string) => getText(`/api/units/${prefix}/dcs`),
  physics: (prefix: string) => getText(`/api/units/${prefix}/physics`),
  async submit(tag: string, value: number, user: string, note: string): Promise<number> {
    const r = await fetch("/api/commands", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tag, value, user, note }),
    });
    const body = (await r.json()) as { id?: number; detail?: string };
    if (!r.ok || body.id === undefined) throw new Error(body.detail ?? `command refused (${r.status})`);
    return body.id;
  },
};
