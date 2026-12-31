import { useRef, useState } from "react";
import { ArrowRight, Search, FileSearch } from "lucide-react";
import { api, useAction, type SectionProps } from "./api";
import { recommend, type Source } from "./discovery";

type Pin = { repository: string; branch: string; sha: string };
type Scope = {
  roadmap_id: string;
  roadmap_version: number;
  lines: number[];
  decision_ids: string[];
  memory_ids: string[];
};
type Index = {
  index_id: string;
  indexed: number;
  eligible: number;
  fetched: number;
  reused: number;
  imports: { source: string; target: string; line: number }[];
  unresolved: number;
};
type Neighbor = { path: string; hops: number };
type Hit = {
  path: string;
  line: number;
  text: string;
  matches: string[];
  imports: Neighbor[];
  dependents: Neighbor[];
};
export type Coverage = {
  withheld?: number[];
  matches: { line: number; paths: string[]; direct: boolean }[];
  indexed: number;
  eligible: number;
  unresolved: number;
  skipped_lines: number;
  line_count: number;
};
type Preview = Coverage & {
  approval: string;
  bytes: number;
  excerpts: {
    path: string;
    kind: string;
    reasons: string[];
    lines: { number: number; text: string }[];
  }[];
};

function CodeSearch({
  url,
  pin,
  index,
}: {
  url: string;
  pin: Pin;
  index: Index;
}) {
  const action = useAction();
  const [query, setQuery] = useState("");
  const [hits, show] = useState<Hit[]>();
  function search() {
    if (!query.trim()) return;
    action.run(async () => {
      show(undefined);
      const result = await api<{ hits: Hit[] }>(url + "search", "POST", {
        ...pin,
        index_id: index.index_id,
        query,
      });
      show(result.hits);
    });
  }
  return (
    <details>
      <summary>Search indexed code</summary>
      <div className="stack">
        <div className="row wrap">
          <input
            placeholder="Search code or concepts"
            aria-label="Search indexed code"
            maxLength={320}
            disabled={action.busy}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              show(undefined);
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                search();
              }
            }}
          />
          <button
            type="button"
            disabled={action.busy || !query.trim()}
            onClick={search}
          >
            <Search />
            Find matches
          </button>
        </div>
        {action.error && (
          <p role="alert" className="error">
            {action.error}
          </p>
        )}
        {hits && !hits.length && <p>No code or path matches in these files.</p>}
        {hits?.map((h) => (
          <div key={h.path}>
            <a
              target="_blank"
              rel="noreferrer"
              href={`https://github.com/${pin.repository}/blob/${pin.sha}/${h.path.split("/").map(encodeURIComponent).join("/")}#L${h.line}`}
            >
              {h.path} · L{h.line}
            </a>
            <pre>{h.text}</pre>
            <small>{h.matches.join(" · ")}</small>
            {[
              ["Imports", h.imports],
              ["Used by", h.dependents],
            ].map(([label, values]) => (
              <div key={String(label)}>
                {(values as Neighbor[]).map((v) => (
                  <small key={v.path}>
                    {String(label)} · {v.path} · {v.hops}{" "}
                    {v.hops === 1 ? "hop" : "hops"}
                    <br />
                  </small>
                ))}
              </div>
            ))}
          </div>
        ))}
      </div>
    </details>
  );
}

export function Guided({
  root,
  go,
  files,
  goals,
  selection,
  scope,
}: Pick<SectionProps, "root" | "go"> & {
  files: Source[];
  goals: string[];
  selection: Pin & { paths: string[] };
  scope?: Scope;
}) {
  const { paths: manual, ...pin } = selection;
  const url = root + "repository/";
  const [paths, choose] = useState(() => [
    ...manual,
    ...recommend(files, goals, manual, { bytes: 192000, count: 16 }).map(
      (r) => r.path,
    ),
  ]);
  const [filter, setFilter] = useState("");
  const [index, setIndex] = useState<Index>();
  const [preview, setPreview] = useState<Preview>();
  const [stage, step] = useState("");
  const request = useRef<string | null>(null);
  const action = useAction();
  const bytes = files.reduce(
    (n, f) => n + (paths.includes(f.path) ? f.size : 0),
    0,
  );
  const visible = files.filter((f) =>
    f.path.toLowerCase().includes(filter.toLowerCase()),
  );
  async function prepare() {
    setPreview(undefined);
    request.current = null;
    step("Reading GitHub files…");
    const next = await api<Index>(url + "index", "POST", { ...pin, paths });
    setIndex(next);
    step("Selecting evidence…");
    setPreview(
      await api<Preview>(url + (scope ? "guide" : "preview"), "POST", {
        ...pin,
        ...(scope ?? { goals }),
        index_id: next.index_id,
      }),
    );
  }
  function downloadEvidence() {
    if (!preview) return;
    const data = { revision: pin, goals, selection: paths, evidence: preview };
    const file = URL.createObjectURL(
      new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
    );
    const link = document.createElement("a");
    link.href = file;
    link.download = `evidence-${pin.sha.slice(0, 12)}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(file), 1000);
  }
  async function submit() {
    if (!preview || !index || !scope) return;
    step("Reviewing evidence…");
    request.current ??= crypto.randomUUID();
    const result = await api<{ id: string }>(url + "guided-review", "POST", {
      ...scope,
      ...pin,
      index_id: index.index_id,
      approval: preview.approval,
      request_key: request.current,
    });
    go("reviews", result.id);
  }
  return (
    <section className="stack guided">
      <div>
        <div className="eyebrow">01 · Choose sources</div>
        <h2>Evidence finder</h2>
        <p>
          Filename suggestions include any files you picked above. Adjust the
          list before indexing. Search and preview run locally. Both check
          GitHub access and count toward your hourly allowance.
        </p>
      </div>
      <details open={!paths.length}>
        <summary>
          Index selection · {paths.length}/16 files ·{" "}
          {bytes.toLocaleString("en-US")} B
        </summary>
        <fieldset>
          <legend>Up to 192,000 bytes</legend>
          <input
            type="search"
            className="fileFilter"
            aria-label="Filter index candidates"
            placeholder="Find a path"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          />
          <div>
            {visible
              .slice()
              .sort(
                (a, b) =>
                  Number(paths.includes(b.path)) -
                  Number(paths.includes(a.path)),
              )
              .slice(0, 150)
              .map((file) => {
                const picked = paths.includes(file.path);
                return (
                  <label key={file.path}>
                    <input
                      type="checkbox"
                      checked={picked}
                      disabled={
                        action.busy ||
                        (!picked &&
                          (paths.length >= 16 || bytes + file.size > 192000))
                      }
                      onChange={() => {
                        choose(
                          picked
                            ? paths.filter((p) => p !== file.path)
                            : [...paths, file.path],
                        );
                        setIndex(undefined);
                        setPreview(undefined);
                        action.clear();
                      }}
                    />
                    <span>{file.path}</span>
                  </label>
                );
              })}
          </div>
          {visible.length > 150 && (
            <small>Showing 150 paths. Filter to narrow the results.</small>
          )}
        </fieldset>
      </details>
      <small>
        {paths.join(" · ") || "No automatic matches. Choose sources above."}
      </small>
      <button
        type="button"
        disabled={action.busy || !paths.length}
        onClick={() => action.run(prepare)}
      >
        <FileSearch />
        {preview ? "Refresh preview" : "Index and preview"}
      </button>
      {action.busy && <small role="status">{stage}</small>}
      {action.error && (
        <p className="error" role="alert">
          {action.error}
        </p>
      )}
      {index && (
        <>
          <div className="row wrap">
            <strong>
              Indexed {index.indexed} of {index.eligible} eligible files
            </strong>
            <span className="badge implemented">
              {index.fetched} fetched · {index.reused} reused
            </span>
          </div>
          <details>
            <summary>
              {index.imports.length} import links · {index.unresolved}{" "}
              unresolved relative imports
            </summary>
            {index.imports.map((e) => (
              <p key={e.source + ":" + e.line}>
                {e.source} · L{e.line} → {e.target}
              </p>
            ))}
          </details>
          <CodeSearch key={index.index_id} url={url} pin={pin} index={index} />
        </>
      )}
      {preview && (
        <>
          <div className="eyebrow">02 · Check coverage</div>
          {preview.matches.map((m) => (
            <div key={m.line}>
              {!scope && <p>{goals[m.line - 1]}</p>}
              <strong>
                L{m.line} ·{" "}
                {m.direct
                  ? "Source match"
                  : m.paths.length
                    ? "Path match only"
                    : "No match"}
              </strong>
              <p>
                {m.paths.join(", ") ||
                  "No evidence selected for this milestone."}
              </p>
            </div>
          ))}
          {preview.skipped_lines > 0 && (
            <small>
              Skipped {preview.skipped_lines} lines longer than 1,200 bytes.
            </small>
          )}
          {!!preview.excerpts.length && (
            <>
              <div className="eyebrow">03 · Inspect the excerpts</div>
              {preview.excerpts.map((e) => (
                <details key={e.path}>
                  <summary>
                    {e.path} · {e.lines.length}{" "}
                    {e.lines.length === 1 ? "line" : "lines"}
                  </summary>
                  <small>
                    {e.kind} · {e.reasons.join(", ")}
                  </small>
                  <pre>
                    {e.lines.map((r) => `${r.number}   ${r.text}`).join("\n")}
                  </pre>
                </details>
              ))}
              {!scope ? (
                <>
                  <p>
                    Matches are leads to investigate. The download includes your
                    goals, public source excerpts and commit details.
                  </p>
                  <button type="button" onClick={downloadEvidence}>
                    Download evidence
                  </button>
                </>
              ) : (
                <>
                  <p>
                    Gemini will receive the displayed source (
                    {preview.line_count}{" "}
                    {preview.line_count === 1 ? "line" : "lines"}), file paths,
                    your selected roadmap lines, {scope.decision_ids.length}{" "}
                    decisions and {scope.memory_ids.length} memories. This uses
                    provider quota. Saved reports retain cited excerpts.
                  </p>
                  <button
                    className="primary"
                    type="button"
                    disabled={action.busy}
                    onClick={() => action.run(submit)}
                  >
                    Review these excerpts <ArrowRight />
                  </button>
                </>
              )}
            </>
          )}
        </>
      )}
    </section>
  );
}
