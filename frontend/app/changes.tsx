import { useState, useRef } from "react";
import { RefreshCw } from "lucide-react";
import { api, useAction, type SectionProps } from "./api";
import type { Report } from "./reviews";

type Delta = {
  pin: { repository: string; branch: string; sha: string };
  base: string;
  files: { path: string; status: string }[];
  affected: { line: number; reason: string }[];
  fits: boolean;
};

type History = {
  status: string;
  ahead: number;
  behind: number;
  commits: { sha: string; title: string }[];
};

function Commits({
  delta,
  url,
  id,
}: {
  delta: Delta;
  url: string;
  id: string;
}) {
  const [history, show] = useState<History>();
  const action = useAction();
  const repo = "https://github.com/" + delta.pin.repository;
  return (
    <div className="stack">
      <div className="row between wrap">
        {!history && (
          <button
            disabled={action.busy}
            onClick={() =>
              action.run(async () => {
                show(
                  await api<History>(url + "commits", "POST", {
                    review_id: id,
                    sha: delta.pin.sha,
                  }),
                );
              })
            }
          >
            {action.busy ? "Loading commits…" : "Show commit summary"}
          </button>
        )}
        <a
          className="revision"
          target="_blank"
          rel="noreferrer"
          href={repo + "/compare/" + delta.base + "..." + delta.pin.sha}
        >
          View comparison on GitHub
        </a>
      </div>
      {action.error && (
        <p className="error" role="alert">
          {action.error}
        </p>
      )}
      {history && (
        <div>
          <strong>
            Branch history · {history.status} · {history.ahead} ahead ·{" "}
            {history.behind} behind
          </strong>
          <p>
            First {history.commits.length} commits ahead of the reviewed
            revision across the whole branch.
          </p>
          {history.commits.map((c) => (
            <p key={c.sha}>
              <a
                className="revision"
                target="_blank"
                rel="noreferrer"
                href={repo + "/commit/" + c.sha}
              >
                {c.sha.slice(0, 8)}
              </a>{" "}
              {c.title}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}

export default function Changes({
  root,
  item,
  go,
}: Pick<SectionProps, "root" | "go"> & { item: Report }) {
  const [delta, set] = useState<Delta>();
  const action = useAction();
  const url = root + "repository/";
  const pending = useRef<string | null>(null);
  async function reassess(result: Delta) {
    pending.current ??= crypto.randomUUID();
    const saved = await api<Report>(url + "reassess", "POST", {
      request_key: pending.current,
      baseline_id: item.id,
      selection: { ...result.pin, paths: result.files.map((f) => f.path) },
      roadmap_id: item.report.roadmap.id,
      roadmap_version: item.report.roadmap.version,
      lines: result.affected.map((a) => a.line),
    });
    go("reviews", saved.id);
  }
  return (
    <section className="panel box stack planView">
      <div className="row between wrap">
        <h2>Since this review</h2>
        <button
          disabled={action.busy}
          onClick={() =>
            action.run(async () => {
              pending.current = null;
              set(undefined);
              set(
                await api<Delta>(url + "changes", "POST", {
                  review_id: item.id,
                }),
              );
            })
          }
        >
          <RefreshCw />
          {action.busy && !delta ? "Checking…" : "Check for changes"}
        </button>
      </div>
      <small>
        Checks the connected GitHub branch on demand. Only previously selected
        files are compared. No Gemini call.
      </small>
      {action.error && (
        <p className="error" role="alert">
          {action.error}
        </p>
      )}
      {delta && (
        <>
          <strong>
            {delta.base === delta.pin.sha
              ? "Branch is still at the reviewed commit"
              : "Checked revision · " + delta.pin.sha.slice(0, 12)}
          </strong>
          {delta.files.map((f) => (
            <div className="row wrap" key={f.path}>
              <span className="badge">{f.status}</span>
              <span>{f.path}</span>
            </div>
          ))}
          {delta.affected.length ? (
            <div>
              <h3>Potentially affected milestones</h3>
              {delta.affected.map((a) => (
                <p key={a.line}>
                  L{a.line} · {a.reason} ·{" "}
                  {
                    item.report.findings.find((f) => f.line === a.line)
                      ?.milestone
                  }
                </p>
              ))}
            </div>
          ) : (
            <p>
              No direct impact found in the saved citations or dependencies.
            </p>
          )}
          {delta.base !== delta.pin.sha && (
            <Commits delta={delta} url={url} id={item.id} />
          )}
          {delta.fits && delta.affected.length > 0 && (
            <div className="stack">
              <p>
                Gemini will receive all {delta.files.length} previously selected
                files at the checked revision and the {delta.affected.length}{" "}
                lines above. Previous decisions and memories are excluded. This
                uses provider quota and saves a separate review.
              </p>
              <button
                className="primary"
                disabled={action.busy}
                onClick={() => action.run(() => reassess(delta))}
              >
                {action.busy ? "Reassessing…" : "Reassess affected lines"}
              </button>
            </div>
          )}
          {!delta.fits && delta.base !== delta.pin.sha && (
            <p>
              {item.report.guidance
                ? "Use Review branch again to preview new excerpts."
                : "Earlier files are unavailable or exceed the review limit. Use Review branch again to select a new scope."}
            </p>
          )}
        </>
      )}
    </section>
  );
}
