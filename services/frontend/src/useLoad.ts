import { useEffect, useState } from "react";

type LoadState<T> = { data: T | null; error: unknown; loading: boolean };

// Runs `load` when the page opens and whenever `deps` change; `reload()` runs
// it again. Old data stays visible while reloading (e.g. the seat map).
export function useLoad<T>(load: () => Promise<T>, deps: unknown[]) {
  const [state, setState] = useState<LoadState<T>>({ data: null, error: null, loading: true });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    // An answer for a page we already left must not overwrite the new page.
    let current = true;
    setState((s) => ({ ...s, error: null, loading: true }));
    load().then(
      (data) => current && setState({ data, error: null, loading: false }),
      (error: unknown) => current && setState((s) => ({ data: s.data, error, loading: false })),
    );
    return () => {
      current = false;
    };
    // `load` is a new function on every render; `deps` says when it really changed.
  }, [...deps, attempt]);

  return { ...state, reload: () => setAttempt((a) => a + 1) };
}
