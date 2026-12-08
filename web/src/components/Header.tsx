import { brand } from "../brand";
import { formatUtc } from "../time";

function Logo() {
  return (
    <svg width="36" height="36" viewBox="0 0 36 36" role="img" aria-label={`${brand.customer} logo`}>
      <rect width="36" height="36" rx="9" fill="#1F7A63" />
      <path d="M8 24c6-1 10-5 12-12 2 5 5 8 9 9-6 2-12 5-21 3z" fill="#E8F6F1" />
      <circle cx="21.5" cy="11.5" r="1.6" fill="#1F7A63" />
    </svg>
  );
}

export function TrendIcon({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <path d="M3 17l5-6 4 4 5-8 4 5" />
    </svg>
  );
}

const PHASE_LABEL: Record<string, string> = { live: "LIVE", catchup: "CATCHING UP", backfill: "BACKFILL" };

export function Header({ phase, now }: { phase: string | null; now: number | undefined }) {
  return (
    <header className="header">
      <div className="brand">
        <Logo />
        <div>
          <div className="brand-name">{brand.customer}</div>
          <div className="brand-site">
            {brand.site} · {brand.siteDescription}
          </div>
        </div>
      </div>
      <div className="header-status">
        <span className={`badge ${phase === "live" ? "badge-live" : "badge-muted"}`}>
          <span className="dot" />
          {phase ? PHASE_LABEL[phase] ?? phase.toUpperCase() : "REPLAY"}
        </span>
        <span className="mono clock">{now === undefined ? "—" : `${formatUtc(now)} UTC`}</span>
        <span className="product">
          <TrendIcon size={14} />
          {brand.product}
        </span>
      </div>
    </header>
  );
}
