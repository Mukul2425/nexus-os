import { useEffect, useState } from "react";

export type User = { id: string; username: string };
export type Project = { demo: boolean; id: string; name: string; created_at: string };
export class RequestError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}
export async function request(
  path: string,
  method = "GET",
  data?: unknown,
  signal?: AbortSignal,
) {
  const file = data instanceof FormData;
  const response = await fetch("/api/" + path, {
    method,
    signal,
    cache: "no-store",
    headers: {
      "X-Nexus-Client": "workspace",
      ...(file || !data ? {} : { "Content-Type": "application/json" }),
    },
    body: file ? data : data ? JSON.stringify(data) : undefined,
  });
  if (!response.ok) {
    if (response.status === 401 && path !== "auth/login")
      window.dispatchEvent(new Event("session-ended"));
    const message = (await response.json().catch(() => null))?.error?.message;
    throw new RequestError(
      message || "Request failed. Please try again.",
      response.status,
    );
  }
  return response;
}
export async function api<T>(
  path: string,
  method = "GET",
  data?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const r = await request(path, method, data, signal);
  return r.status === 204 ? (undefined as T) : await r.json();
}
export function useData<T>(path: string | null, refreshKey?: string) {
  const [state, set] = useState<{ path: string; data?: T; error?: string }>();
  const [version, refresh] = useState(0);
  useEffect(() => {
    if (!path) return;
    const c = new AbortController();
    api<T>(path, "GET", undefined, c.signal)
      .then((data) => {
        if (!c.signal.aborted) set({ path, data });
      })
      .catch((e) => {
        if (!c.signal.aborted) set({ path, error: e.message });
      });
    return () => c.abort();
  }, [path, version, refreshKey]);
  return {
    ...(state?.path === path ? state : {}),
    reload: () => refresh((v) => v + 1),
  };
}
export function useAction() {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return { run, busy, error, clear: () => setError("") };
}
export type Thread = { id: string; title: string; updated_at: string };
export type Citation = {
  document: string;
  document_id: string;
  version: number;
  chunk_id: number;
};
export type Entry = {
  id: string;
  role: string;
  content: string;
  sources?: Citation[];
};
export type SectionProps = {
  preview?: boolean;
  draft: (item: import("./continuity").Action) => void;
  root: string;
  id: string;
  go: (tab: string, id?: string) => void;
  refresh: () => void;
  threads: Thread[];
};
