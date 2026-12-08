import { useEffect, useState } from "react";

export interface Polled<T> {
  data: T | undefined;
  error: string | undefined;
}

/** Load `load()` now and every `intervalMs` (null: once), again whenever `deps` change. Stale results are dropped. */
export function usePoll<T>(load: () => Promise<T>, deps: readonly unknown[], intervalMs: number | null): Polled<T> {
  const [state, setState] = useState<Polled<T>>({ data: undefined, error: undefined });
  useEffect(() => {
    let current = true;
    const run = (): void => {
      load().then(
        (data) => current && setState({ data, error: undefined }),
        (e: unknown) => current && setState((s) => ({ data: s.data, error: e instanceof Error ? e.message : String(e) })),
      );
    };
    run();
    const id = intervalMs === null ? undefined : window.setInterval(run, intervalMs);
    return () => {
      current = false;
      if (id !== undefined) window.clearInterval(id);
    };
  }, [...deps, intervalMs]);
  return state;
}
