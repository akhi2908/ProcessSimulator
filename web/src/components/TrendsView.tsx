import { useMemo, useRef, useState } from "react";
import { api, type EventRow, type LatestValue, type Point, type SiteInfo, type TagInfo } from "../api";
import { defaultTrends, keyValues } from "../brand";
import { companionSetpoint, formatValue, holdTo, toCsv, unitLabel, unitOf } from "../format";
import { formatUtc, fromInputValue, SPAN_UNITS, type SpanUnit, toInputValue, windowStart } from "../time";
import { usePoll } from "../usePoll";
import { type ChartLine, TrendChart } from "./TrendChart";

const PALETTE = ["#4C9AFF", "#B392F0", "#39C5CF", "#7EE787", "#FF7B72", "#D2A8FF", "#79C0FF"];
const SP_COLOR = "#F5A524";

type YMode = "auto" | "instrument" | "manual";

interface Props {
  site: SiteInfo;
  tags: TagInfo[];
  byName: ReadonlyMap<string, TagInfo>;
  latest: ReadonlyMap<string, LatestValue>;
  selected: string[];
  toggle: (tag: string) => void;
  onBrowseAll: () => void;
  onChangeSetpoint: () => void;
}

interface Loaded {
  window: [number, number];
  series: Record<string, Point[]>;
  entries: (EventRow & { user?: string })[];
}

function Segmented<T extends string>(props: { label: string; value: T; options: { value: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="segmented" role="group" aria-label={props.label}>
      {props.options.map((o) => (
        <button key={o.value} type="button" aria-pressed={props.value === o.value} onClick={() => props.onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

function KeyValues({ byName, latest }: { byName: ReadonlyMap<string, TagInfo>; latest: ReadonlyMap<string, LatestValue> }) {
  const tiles = keyValues.filter((k) => byName.has(k.tag));
  if (tiles.length === 0) return null;
  return (
    <section className="kpis" aria-label="Key values">
      {tiles.map(({ tag, label }) => {
        const info = byName.get(tag) as TagInfo;
        const sp = companionSetpoint(info, byName);
        const mode = info.loop ? latest.get(`${info.loop}.MODE`) : undefined;
        return (
          <div key={tag} className="kpi">
            <div className="kpi-label">{label}</div>
            <div className="kpi-value mono">
              {formatValue(latest.get(tag)?.value ?? null, info)} <span className="muted">{unitLabel(info.units)}</span>
            </div>
            <div className={sp ? "kpi-sub sp" : "kpi-sub"}>
              {sp
                ? `Setpoint ${formatValue(latest.get(sp.tag)?.value ?? null, sp)}` +
                  (mode ? ` · ${formatValue(mode.value, byName.get(mode.tag))}` : "")
                : tag}
            </div>
          </div>
        );
      })}
    </section>
  );
}

function TagRail(props: { tags: TagInfo[]; site: SiteInfo; selected: string[]; toggle: (t: string) => void; onBrowseAll: () => void }) {
  const [search, setSearch] = useState("");
  const q = search.trim().toLowerCase();
  const featured = new Set([...props.selected, ...keyValues.map((k) => k.tag), ...defaultTrends]);
  const shown = q
    ? props.tags.filter((t) => t.tag.toLowerCase().includes(q) || t.description.toLowerCase().includes(q)).slice(0, 60)
    : props.tags.filter((t) => featured.has(t.tag));
  const colorOf = (tag: string): string | undefined => {
    const i = props.selected.indexOf(tag);
    return i < 0 ? undefined : PALETTE[i % PALETTE.length];
  };
  return (
    <aside className="rail">
      <label htmlFor="tag-search" className="eyebrow">
        Tags
      </label>
      <input id="tag-search" type="search" className="input" placeholder={`Search ${props.tags.length} tags…`}
        value={search} onChange={(e) => setSearch(e.target.value)} />
      {props.site.units.map((u) => {
        const rows = shown.filter((t) => unitOf(t.tag) === u.prefix);
        if (rows.length === 0) return null;
        return (
          <div key={u.prefix}>
            <div className="rail-group">
              {u.prefix} · {u.title}
            </div>
            <ul className="rail-list">
              {rows.map((t) => {
                const color = colorOf(t.tag);
                return (
                  <li key={t.tag}>
                    <button type="button" className={color ? "rail-tag on" : "rail-tag"} aria-pressed={Boolean(color)}
                      title={t.description} onClick={() => props.toggle(t.tag)}>
                      <span className="swatch" style={color ? { background: color, borderColor: color } : undefined} />
                      <span className="mono">{t.tag.slice(u.prefix.length + 1)}</span>
                      <span className="muted rail-units">{unitLabel(t.units)}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        );
      })}
      {q && shown.length === 0 && <p className="muted">No tag matches “{search}”.</p>}
      <button type="button" className="button wide" onClick={props.onBrowseAll}>
        Browse all {props.tags.length} tags →
      </button>
      <p className="muted small">Click a tag to trend it. A controller's PV is drawn with its setpoint (dashed).</p>
    </aside>
  );
}

function download(name: string, text: string): void {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}

export function TrendsView({ site, tags, byName, latest, selected, toggle, onBrowseAll, onChangeSetpoint }: Props) {
  const [mode, setMode] = useState<"live" | "fixed">("live");
  const [count, setCount] = useState(12);
  const [unit, setUnit] = useState<SpanUnit>("hours");
  const [fixedStart, setFixedStart] = useState("");
  const [fixedEnd, setFixedEnd] = useState("");
  const [yMode, setYMode] = useState<YMode>("auto");
  const [manual, setManual] = useState<Record<string, { lo: string; hi: string }>>({});

  const liveWindow: [number, number] = [windowStart(site.now, count, unit), site.now];
  const fixedWindow: [number, number] = [fromInputValue(fixedStart), fromInputValue(fixedEnd)];
  const windowRef = useRef(liveWindow);
  windowRef.current = mode === "live" ? liveWindow : fixedWindow;
  const fixedValid = fixedWindow[0] < fixedWindow[1];

  const charts = selected.filter((t) => byName.has(t)).map((t) => byName.get(t) as TagInfo);
  const queried = charts.flatMap((t) => [t.tag, ...(companionSetpoint(t, byName) ? [`${t.loop}.SP`] : [])]);
  const isLive = site.phase !== null;

  const { data, error } = usePoll<Loaded>(
    async () => {
      const [start, end] = windowRef.current;
      if (!(start < end)) return { window: [start, end], series: {}, entries: [] };
      const [series, entries] = await Promise.all([
        Promise.all(queried.map((t) => api.query(t, start, end))),
        isLive ? api.journal(start, end) : api.events(start, end),
      ]);
      return { window: [start, end], series: Object.fromEntries(series.map((s) => [s.tag, s.points])), entries };
    },
    mode === "live" ? [queried.join(","), mode, count, unit, isLive] : [queried.join(","), mode, fixedStart, fixedEnd, isLive],
    mode === "live" ? 2000 : null,
  );

  const markers = useMemo(() => (data ? data.entries.map((e) => e.timestamp) : []), [data]);

  const freeze = (): void => {
    const [s, e] = liveWindow;
    setFixedStart(toInputValue(s));
    setFixedEnd(toInputValue(e));
    setMode("fixed");
  };

  const yRangeOf = (t: TagInfo): [number, number] | null => {
    if (yMode === "instrument" && t.range_lo !== null && t.range_hi !== null && t.range_hi > t.range_lo) {
      return [t.range_lo, t.range_hi];
    }
    if (yMode === "manual") {
      const m = manual[t.tag];
      const lo = m ? Number.parseFloat(m.lo) : Number.NaN;
      const hi = m ? Number.parseFloat(m.hi) : Number.NaN;
      if (hi > lo) return [lo, hi];
    }
    return null;
  };

  const setManualFor = (tag: string, side: "lo" | "hi", value: string, points: Point[]): void => {
    setManual((m) => {
      const values = points.map((p) => p[1]).filter((v): v is number => v !== null);
      const base = m[tag] ?? {
        lo: values.length ? String(Math.min(...values)) : "0",
        hi: values.length ? String(Math.max(...values)) : "1",
      };
      return { ...m, [tag]: { ...base, [side]: value } };
    });
  };

  const exportCsv = (): void => {
    if (!data) return;
    const csv = toCsv(queried.map((tag) => ({ tag, points: data.series[tag] ?? [] })));
    const [s, e] = data.window;
    download(`trends_${toInputValue(s).replace(/[-:]/g, "")}_${toInputValue(e).replace(/[-:]/g, "")}.csv`, csv);
  };

  return (
    <div className="with-rail">
      <TagRail tags={tags} site={site} selected={selected} toggle={toggle} onBrowseAll={onBrowseAll} />
      <main className="content">
        <KeyValues byName={byName} latest={latest} />

        <div className="toolbar">
          <Segmented label="Window" value={mode}
            options={[{ value: "live", label: "Live" }, { value: "fixed", label: "Fixed range" }]}
            onChange={(v) => (v === "fixed" ? freeze() : setMode("live"))} />
          {mode === "live" ? (
            <div className="field-row">
              <label htmlFor="last-n">Last</label>
              <input id="last-n" type="number" min={1} className="input mono narrow" value={count}
                onChange={(e) => setCount(Math.max(1, Number.parseInt(e.target.value, 10) || 1))} />
              <label htmlFor="last-unit" className="sr-only">Unit</label>
              <select id="last-unit" className="input" value={unit} onChange={(e) => setUnit(e.target.value as SpanUnit)}>
                {SPAN_UNITS.map((u) => (
                  <option key={u} value={u}>{u}</option>
                ))}
              </select>
            </div>
          ) : (
            <div className="field-row">
              <label htmlFor="from">From</label>
              <input id="from" type="datetime-local" className="input mono" value={fixedStart} onChange={(e) => setFixedStart(e.target.value)} />
              <label htmlFor="to">to</label>
              <input id="to" type="datetime-local" className="input mono" value={fixedEnd} onChange={(e) => setFixedEnd(e.target.value)} />
              <span className="muted">UTC</span>
            </div>
          )}
          <Segmented label="Y axis" value={yMode}
            options={[{ value: "auto", label: "Auto" }, { value: "instrument", label: "Instrument range" }, { value: "manual", label: "Manual" }]}
            onChange={setYMode} />
          <button type="button" className="button push-right" onClick={exportCsv} disabled={!data || charts.length === 0}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path d="M12 3v12m0 0l-5-5m5 5l5-5M4 21h16" />
            </svg>
            Export CSV
          </button>
        </div>

        {mode === "fixed" && !fixedValid && <p className="notice">Set a start before the end.</p>}
        {error && <p className="notice error">Could not load trends: {error}</p>}

        <section className="charts" aria-label="Trends">
          {charts.length === 0 && <p className="empty">No tags selected. Pick tags in the list on the left.</p>}
          {charts.map((t, i) => {
            const sp = companionSetpoint(t, byName);
            const end = data?.window[1] ?? 0;
            const points = holdTo(data?.series[t.tag] ?? [], end);
            const lines: ChartLine[] = [{ label: t.tag, color: PALETTE[i % PALETTE.length], points }];
            if (sp) {
              lines.push({ label: sp.tag, color: SP_COLOR, points: holdTo(data?.series[sp.tag] ?? [], end), dashed: true, stepped: true });
            }
            const now = latest.get(t.tag);
            return (
              <figure key={t.tag} className="card chart-card">
                <figcaption className="chart-head">
                  <span className="mono strong">{t.tag}</span>
                  <span className="muted">{t.description}</span>
                  <span className="chart-now mono">
                    <span style={{ color: lines[0].color }}>{sp ? "PV " : ""}{formatValue(now?.value ?? null, t)}</span>
                    {sp && <span style={{ color: SP_COLOR }}>SP {formatValue(latest.get(sp.tag)?.value ?? null, sp)}</span>}
                    <span className="muted">{unitLabel(t.units)}</span>
                    <button type="button" className="icon-button" aria-label={`Remove ${t.tag}`} onClick={() => toggle(t.tag)}>×</button>
                  </span>
                </figcaption>
                {yMode === "manual" && (
                  <div className="field-row small">
                    <label htmlFor={`lo-${t.tag}`}>y min</label>
                    <input id={`lo-${t.tag}`} type="number" className="input mono narrow" value={manual[t.tag]?.lo ?? ""}
                      onChange={(e) => setManualFor(t.tag, "lo", e.target.value, points)} />
                    <label htmlFor={`hi-${t.tag}`}>max</label>
                    <input id={`hi-${t.tag}`} type="number" className="input mono narrow" value={manual[t.tag]?.hi ?? ""}
                      onChange={(e) => setManualFor(t.tag, "hi", e.target.value, points)} />
                  </div>
                )}
                <TrendChart lines={lines} xRange={data?.window ?? windowRef.current} yRange={yRangeOf(t)}
                  yLabel={unitLabel(t.units) || "value"} markers={markers} />
              </figure>
            );
          })}

          <section className="card entries" aria-label="Operator entries">
            <div className="entries-head">
              <h2>Operator entries</h2>
              <span className="muted">in this window · dashed lines on the charts</span>
              {isLive && (
                <button type="button" className="link push-right" onClick={onChangeSetpoint}>
                  Change a setpoint →
                </button>
              )}
            </div>
            {data && data.entries.length > 0 ? (
              <div className="table-box">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Time (UTC)</th>
                      <th>Tag</th>
                      <th className="num">From → to</th>
                      {isLive && <th>User</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {[...data.entries].reverse().slice(0, 12).map((e) => (
                      <tr key={`${e.timestamp}-${e.tag}`}>
                        <td className="mono">{formatUtc(e.timestamp)}</td>
                        <td className="mono">{e.tag}</td>
                        <td className="mono num">
                          {formatValue(e.previous, byName.get(e.tag))} → {formatValue(e.value, byName.get(e.tag))}
                        </td>
                        {isLive && <td>{e.user}</td>}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="muted">No setpoint, mode or output changes in this window.</p>
            )}
          </section>
        </section>
      </main>
    </div>
  );
}
