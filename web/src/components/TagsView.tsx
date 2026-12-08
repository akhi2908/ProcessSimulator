import { useState } from "react";
import type { LatestValue, Role, SiteInfo, TagInfo } from "../api";
import { formatValue, qualityLabel, unitLabel, unitOf } from "../format";

const PAGE = 25;
const ROLES: { value: Role | ""; label: string }[] = [
  { value: "", label: "All" },
  { value: "IND", label: "Measurements" },
  { value: "PV", label: "Controller PV" },
  { value: "SP", label: "Setpoints" },
  { value: "OP", label: "Outputs" },
  { value: "MODE", label: "Modes" },
];

interface Props {
  site: SiteInfo;
  tags: TagInfo[];
  latest: ReadonlyMap<string, LatestValue>;
  selected: string[];
  toggle: (tag: string) => void;
  onTrend: () => void;
}

export function TagsView({ site, tags, latest, selected, toggle, onTrend }: Props) {
  const [search, setSearch] = useState("");
  const [plant, setPlant] = useState("");
  const [role, setRole] = useState<Role | "">("");
  const [cls, setCls] = useState("");
  const [page, setPage] = useState(0);

  const classes = [...new Set(tags.map((t) => t.instrument_class).filter((c): c is string => Boolean(c)))].sort();
  const q = search.trim().toLowerCase();
  const rows = tags.filter(
    (t) =>
      (!q || t.tag.toLowerCase().includes(q) || t.description.toLowerCase().includes(q)) &&
      (!plant || unitOf(t.tag) === plant) &&
      (!role || t.role === role) &&
      (!cls || t.instrument_class === cls),
  );
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  const p = Math.min(page, pages - 1);
  const shown = rows.slice(p * PAGE, (p + 1) * PAGE);
  const counts = site.units.map((u) => `${u.title.split(" ")[0]} ${tags.filter((t) => unitOf(t.tag) === u.prefix).length}`);
  const filter = (set: (v: string) => void) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    set(e.target.value);
    setPage(0);
  };

  return (
    <main className="page">
      <div className="page-head">
        <h1>All tags</h1>
        <span className="muted">
          {tags.length} tags · {counts.join(" · ")}
        </span>
        <button type="button" className="button primary push-right" onClick={onTrend} disabled={selected.length === 0}>
          Trend {selected.length} selected →
        </button>
      </div>

      <div className="card filters">
        <label htmlFor="q" className="sr-only">Search tags</label>
        <input id="q" type="search" className="input grow" placeholder="Search tag or description…" value={search} onChange={filter(setSearch)} />
        <label htmlFor="f-plant">Plant</label>
        <select id="f-plant" className="input" value={plant} onChange={filter(setPlant)}>
          <option value="">All</option>
          {site.units.map((u) => (
            <option key={u.prefix} value={u.prefix}>{u.title}</option>
          ))}
        </select>
        <label htmlFor="f-role">Type</label>
        <select id="f-role" className="input" value={role} onChange={filter((v) => setRole(v as Role | ""))}>
          {ROLES.map((r) => (
            <option key={r.value} value={r.value}>{r.label}</option>
          ))}
        </select>
        <label htmlFor="f-class">Class</label>
        <select id="f-class" className="input" value={cls} onChange={filter(setCls)}>
          <option value="">All</option>
          {classes.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      </div>

      <div className="card table-box">
        <table className="table">
          <thead>
            <tr>
              <th><span className="sr-only">Trend</span></th>
              <th>Tag</th>
              <th>Description</th>
              <th>Plant</th>
              <th>Type</th>
              <th>Class</th>
              <th className="num">Latest value</th>
              <th>Quality</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((t) => {
              const v = latest.get(t.tag);
              const q = v ? qualityLabel(v.quality) : "—";
              return (
                <tr key={t.tag}>
                  <td>
                    <input type="checkbox" aria-label={`Trend ${t.tag}`} checked={selected.includes(t.tag)} onChange={() => toggle(t.tag)} />
                  </td>
                  <td className="mono nowrap">{t.tag}</td>
                  <td>{t.description}</td>
                  <td className="muted">{site.units.find((u) => u.prefix === unitOf(t.tag))?.title.split(" ")[0]}</td>
                  <td><span className="chip">{t.role}</span></td>
                  <td className="muted">{t.instrument_class}</td>
                  <td className="mono num nowrap">
                    {formatValue(v?.value ?? null, t)} <span className="muted">{t.role === "MODE" ? "" : unitLabel(t.units)}</span>
                  </td>
                  <td><span className={`quality q-${q}`}>● {q}</span></td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {rows.length === 0 && <p className="empty">No tag matches these filters.</p>}
      </div>

      <div className="pager">
        <span className="muted">
          {rows.length === 0 ? 0 : p * PAGE + 1}–{Math.min((p + 1) * PAGE, rows.length)} of {rows.length}
        </span>
        <button type="button" className="button push-right" disabled={p === 0} onClick={() => setPage(p - 1)}>← Previous</button>
        <button type="button" className="button" disabled={p >= pages - 1} onClick={() => setPage(p + 1)}>Next →</button>
      </div>
    </main>
  );
}
