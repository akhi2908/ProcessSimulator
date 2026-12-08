import { useEffect, useMemo, useState } from "react";
import { api, type LatestValue, type TagInfo } from "./api";
import { defaultTrends } from "./brand";
import { Header, TrendIcon } from "./components/Header";
import { PlantViews } from "./components/PlantViews";
import { SetpointView } from "./components/SetpointView";
import { TagsView } from "./components/TagsView";
import { TrendsView } from "./components/TrendsView";
import { usePoll } from "./usePoll";

type View = "trends" | "pid" | "dcs" | "setpoint" | "tags" | "physics";

const VIEWS: { id: View; label: string; icon: string; liveOnly?: boolean }[] = [
  { id: "trends", label: "Trends", icon: "" },
  { id: "pid", label: "P&ID", icon: "M9 12h6M6 9a3 3 0 100 6 3 3 0 000-6zm12 0a3 3 0 100 6 3 3 0 000-6z" },
  { id: "dcs", label: "DCS", icon: "M5 4h14a2 2 0 012 2v12a2 2 0 01-2 2H5a2 2 0 01-2-2V6a2 2 0 012-2zM3 10h18M9 10v10" },
  { id: "setpoint", label: "Setpoint change", icon: "M4 6h10M4 12h16M4 18h7M17 4v4M14 16v4", liveOnly: true },
  { id: "tags", label: "Tags", icon: "M4 6h16M4 12h16M4 18h16" },
  { id: "physics", label: "Physics", icon: "M6 3h9l4 4v14H6zM9 12h7M9 16h7" },
];

const STORAGE_KEY = "plantsim.trends";

function viewFromHash(): View {
  const h = window.location.hash.slice(1);
  return VIEWS.some((v) => v.id === h) ? (h as View) : "trends";
}

function loadSelection(): string[] {
  try {
    const v: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null");
    return Array.isArray(v) && v.every((t) => typeof t === "string") ? v : defaultTrends;
  } catch {
    return defaultTrends;
  }
}

export function App() {
  const [view, setView] = useState<View>(viewFromHash);
  const [selected, setSelected] = useState<string[]>(loadSelection);
  const site = usePoll(() => api.site(), [], 2000);
  const tags = usePoll(() => api.tags(), [], null);
  const latest = usePoll(() => api.latest(), [], 2000);

  useEffect(() => {
    const onHash = (): void => setView(viewFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  useEffect(() => localStorage.setItem(STORAGE_KEY, JSON.stringify(selected)), [selected]);

  const byName = useMemo(() => new Map<string, TagInfo>((tags.data ?? []).map((t) => [t.tag, t])), [tags.data]);
  const latestByTag = useMemo(() => new Map<string, LatestValue>((latest.data ?? []).map((v) => [v.tag, v])), [latest.data]);
  const go = (v: View): void => {
    window.location.hash = v;
  };
  const toggle = (tag: string): void =>
    setSelected((s) => (s.includes(tag) ? s.filter((t) => t !== tag) : [...s, tag]));

  const s = site.data;
  const error = site.error ?? tags.error;
  const views = VIEWS.filter((v) => !v.liveOnly || s?.phase);
  return (
    <div className="app">
      <Header phase={s?.phase ?? null} now={s?.now} />
      <nav className="tabs" aria-label="Views">
        {views.map((v) => (
          <a key={v.id} href={`#${v.id}`} className="tab" aria-current={view === v.id ? "page" : undefined}>
            {v.icon ? (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <path d={v.icon} />
              </svg>
            ) : (
              <TrendIcon />
            )}
            {v.label}
          </a>
        ))}
      </nav>
      {error && !s && <p className="notice error page">Can't reach the PlantSim API: {error}</p>}
      {s && tags.data && (
        <>
          {view === "trends" && (
            <TrendsView site={s} tags={tags.data} byName={byName} latest={latestByTag} selected={selected} toggle={toggle}
              onBrowseAll={() => go("tags")} onChangeSetpoint={() => go("setpoint")} />
          )}
          {view === "tags" && (
            <TagsView site={s} tags={tags.data} latest={latestByTag} selected={selected} toggle={toggle} onTrend={() => go("trends")} />
          )}
          {view === "setpoint" && <SetpointView site={s} tags={tags.data} latest={latestByTag} />}
          {(view === "pid" || view === "dcs" || view === "physics") && <PlantViews site={s} view={view} />}
        </>
      )}
    </div>
  );
}
