import { useState } from "react";
import { api, type LatestValue, type SiteInfo, type TagInfo } from "../api";
import { formatUtc } from "../time";
import { formatValue, unitLabel } from "../format";
import { usePoll } from "../usePoll";

interface Props {
  site: SiteInfo;
  tags: TagInfo[];
  latest: ReadonlyMap<string, LatestValue>;
}

const SETTABLE = new Set(["SP", "MODE", "OP"]);

function EntryForm({ site, tags, latest }: Props) {
  const settable = tags.filter((t) => SETTABLE.has(t.role));
  const [tag, setTag] = useState(settable[0]?.tag ?? "");
  const [value, setValue] = useState("");
  const [user, setUser] = useState("");
  const [note, setNote] = useState("");
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);
  const info = settable.find((t) => t.tag === tag);
  const current = latest.get(tag)?.value ?? null;

  const send = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    const v = Number.parseFloat(value);
    if (!info || Number.isNaN(v)) return setResult({ ok: false, text: "Enter a number." });
    try {
      const id = await api.submit(tag, v, user, note);
      setResult({
        ok: true,
        text: `Command ${id} queued: ${tag} = ${v}` + (site.phase === "live" ? "" : ` (applied once the site is live; now ${site.phase})`),
      });
      setValue("");
      setNote("");
    } catch (err) {
      setResult({ ok: false, text: err instanceof Error ? err.message : String(err) });
    }
  };

  return (
    <form className="card form" onSubmit={send}>
      <h2>Operator entry</h2>
      <label htmlFor="sp-tag">Tag</label>
      <select id="sp-tag" className="input" value={tag} onChange={(e) => { setTag(e.target.value); setValue(""); setResult(null); }}>
        {settable.map((t) => (
          <option key={t.tag} value={t.tag}>{t.tag} — {t.description}</option>
        ))}
      </select>
      <p className="muted small">
        Now: <span className="mono">{formatValue(current, info)} {info?.role === "MODE" ? "" : unitLabel(info?.units ?? null)}</span>
        {info?.role === "MODE" && " · enter 0 for MAN, 1 for AUTO"}
        {info?.role === "OP" && " · outputs can only be set in MAN"}
      </p>
      <label htmlFor="sp-value">New value</label>
      <input id="sp-value" type="number" step="any" className="input mono" required value={value}
        placeholder={current === null ? "" : String(current)} onChange={(e) => setValue(e.target.value)} />
      <label htmlFor="sp-user">Your name</label>
      <input id="sp-user" className="input" required value={user} onChange={(e) => setUser(e.target.value)} />
      <label htmlFor="sp-note">Note (optional)</label>
      <input id="sp-note" className="input" value={note} onChange={(e) => setNote(e.target.value)} />
      <button type="submit" className="button primary">Send</button>
      {result && <p className={result.ok ? "notice ok" : "notice error"} role="status">{result.text}</p>}
    </form>
  );
}

export function SetpointView(props: Props) {
  const isLive = props.site.phase !== null;
  const commands = usePoll(() => api.commands(), [isLive], isLive ? 2000 : null);
  const journal = usePoll(() => api.journal(), [isLive], isLive ? 2000 : null);
  if (!isLive) {
    return (
      <main className="page">
        <p className="empty">This store is a replay, not a running site, so setpoints can't be changed here.</p>
      </main>
    );
  }
  return (
    <main className="page split">
      <EntryForm {...props} />
      <div className="stack">
        <section className="card">
          <h2>Commands</h2>
          <div className="table-box">
            <table className="table">
              <thead>
                <tr><th>#</th><th>Submitted (UTC)</th><th>Tag</th><th className="num">Value</th><th>User</th><th>Status</th><th>Reason</th></tr>
              </thead>
              <tbody>
                {(commands.data ?? []).slice(0, 50).map((c) => (
                  <tr key={c.id}>
                    <td className="mono">{c.id}</td>
                    <td className="mono nowrap">{c.submitted_at.replace("T", " ").replace("Z", "")}</td>
                    <td className="mono">{c.tag}</td>
                    <td className="mono num">{c.value}</td>
                    <td>{c.user}</td>
                    <td><span className={`status s-${c.status}`}>{c.status}</span></td>
                    <td className="muted">{c.reason ?? ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {commands.data?.length === 0 && <p className="muted">No commands yet.</p>}
          </div>
        </section>
        <section className="card">
          <h2>Journal <span className="muted">(latest 200)</span></h2>
          <div className="table-box">
            <table className="table">
              <thead>
                <tr><th>Plant time (UTC)</th><th>Tag</th><th className="num">From → to</th><th>User</th><th>Note</th></tr>
              </thead>
              <tbody>
                {(journal.data ?? []).slice(-200).reverse().map((j) => (
                  <tr key={`${j.timestamp}-${j.tag}-${j.user}`}>
                    <td className="mono nowrap">{formatUtc(j.timestamp)}</td>
                    <td className="mono">{j.tag}</td>
                    <td className="mono num">{j.previous ?? "—"} → {j.value ?? "—"}</td>
                    <td>{j.user}</td>
                    <td className="muted">{j.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {journal.data?.length === 0 && <p className="muted">The journal is empty.</p>}
          </div>
        </section>
      </div>
    </main>
  );
}
