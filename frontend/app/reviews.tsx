import Changes from "./changes";
import { Guided, type Coverage } from "./guided";
import { Suggestions } from "./suggestions";
import type { Source } from "./discovery";
import type { Checks, Decision } from "./decisions";
import { Discussion } from "./discussion";
import { Comparison } from "./continuity";
import { useMemo, useRef, useState } from "react";
import {
  ArrowRight,
  BookOpenCheck,
  ChevronRight,
  Download,
  Plus,
  Trash2,
} from "lucide-react";
import { api, useAction, useData, type SectionProps } from "./api";
import { Loading, Empty, when } from "./ui";
import type { Doc, Revision, Memories } from "./library";

type Summary = { id: string; title: string; created_at: string };
type Finding = {
  line: number;
  milestone: string;
  status: string;
  reason: string;
  evidence: {
    line: number;
    text: string;
    path?: string;
    source_line?: number;
    url?: string;
  }[];
  next_step: string;
  acceptance: string;
  decision: string;
  note: string;
};
export type Report = Summary & {
  report: {
    sample?: boolean;
    guidance?: Coverage;
    reassessment?: { baseline: string; sha: string; previous_count: number };
    findings: Finding[];
    roadmap: Doc;
    snapshot: {
      name: string;
      version?: number;
      sha?: string;
      branch?: string;
      paths?: string[];
      blob_ids?: Record<string, string>;
    };
    engineering_decisions?: Pick<Decision, "id" | "statement" | "rationale">[];
    decisions: string[];
  };
};

function download(item: Report) {
  const { findings, roadmap, snapshot, decisions } = item.report;
  const markdown = [
    item.report.sample ? "# Sample project review" : "# Project review",
    item.created_at,
    ...(item.report.guidance
      ? [
          `Excerpts only · ${item.report.guidance.line_count} lines · ${item.report.guidance.indexed} of ${item.report.guidance.eligible} eligible files indexed`,
        ]
      : []),
    `Roadmap: ${roadmap.name} v${roadmap.version}`,
    snapshot.sha
      ? `GitHub: ${snapshot.name} · ${snapshot.branch} @ ${snapshot.sha}\n\nSelected files: ${snapshot.paths?.join(", ")}`
      : `Snapshot: ${snapshot.name} v${snapshot.version}`,
    ...decisions.map((m) => "Memory: " + m),
    ...(item.report.engineering_decisions || []).map(
      (d) => "Decision: " + d.statement + " — " + d.rationale,
    ),
    ...findings.flatMap((f) => [
      `## L${f.line} · ${f.milestone} (${f.status})`,
      f.reason,
      ...f.evidence.map((e) =>
        e.url
          ? `[${e.path} L${e.source_line}](${e.url})\n\n> ${e.text}`
          : `> Snapshot L${e.line}: ${e.text}`,
      ),
      `Next step (${f.decision}): ${f.next_step}`,
      "Acceptance: " + f.acceptance,
      f.note && "Correction: " + f.note,
    ]),
  ]
    .filter(Boolean)
    .join("\n\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([markdown], { type: "text/markdown" }),
  );
  link.download = "review-" + item.id + ".md";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
function Row({
  row,
  url,
  reload,
}: {
  row: Finding;
  url: string;
  reload: () => void;
}) {
  const action = useAction();
  const [note, set] = useState(row.note);
  function save(decision: string) {
    action.run(async () => {
      await api(url, "PATCH", { line: row.line, note, decision });
      reload();
    });
  }
  return (
    <article id={`finding-${row.line}`} className="panel box stack">
      <div className="row wrap">
        <span className={"badge " + row.status}>{row.status}</span>
        <small>Roadmap line {row.line}</small>
      </div>
      <h2>{row.milestone}</h2>
      <p>{row.reason}</p>
      {!!row.evidence.length && (
        <details>
          <summary>
            Snapshot evidence · {row.evidence.length}{" "}
            {row.evidence.length === 1 ? "line" : "lines"}
          </summary>
          {row.evidence.map((e, i) => (
            <pre key={i}>
              {e.url ? (
                <>
                  <a
                    className="revision"
                    href={e.url}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {e.path} · L{e.source_line}
                  </a>
                  {"\n"}
                </>
              ) : (
                `L${e.line} `
              )}
              {e.text}
            </pre>
          ))}
        </details>
      )}
      <div>
        <strong>Next step</strong>
        <p>{row.next_step}</p>
      </div>
      <div>
        <strong>Acceptance test</strong>
        <p>{row.acceptance}</p>
      </div>
      <label>
        Correction or note
        <input
          value={note}
          maxLength={1000}
          onChange={(e) => set(e.target.value)}
          placeholder="Add your assessment"
        />
      </label>
      <div className="row wrap">
        <button
          disabled={action.busy}
          onClick={() => save("accepted")}
          className={row.decision === "accepted" ? "primary" : ""}
        >
          {row.decision === "accepted" ? "Accepted" : "Accept"}
        </button>
        <button
          disabled={action.busy}
          onClick={() => save("dismissed")}
          className={row.decision === "dismissed" ? "primary" : ""}
        >
          {row.decision === "dismissed" ? "Dismissed" : "Dismiss"}
        </button>
        <button
          disabled={action.busy || note === row.note}
          onClick={() => save(row.decision)}
        >
          Save note
        </button>
      </div>
      {action.error && <p className="error">{action.error}</p>}
    </article>
  );
}

type ReviewProps = Pick<
  SectionProps,
  "root" | "id" | "go" | "draft" | "preview"
> & {
  prior?: Report["report"];
  discovery?: { files: Source[]; select: (paths: string[]) => void };
  selection?: {
    repository: string;
    branch: string;
    sha: string;
    paths: string[];
  };
};
export default function Reviews({
  root,
  id,
  go,
  draft,
  preview,
  selection,
  discovery,
  prior,
}: ReviewProps) {
  const url = root + "reviews",
    action = useAction();
  const history = useData<Summary[]>(url);
  const [plan, setPlan] = useState(""),
    [code, setCode] = useState("");
  const [lines, select] = useState<number[]>([]),
    [chosen, choose] = useState<string[]>([]);
  const docs = useData<Doc[]>(id === "new" ? root + "documents" : null);
  const [included, include] = useState<string[]>([]);
  const records = useData<Decision[]>(id === "new" ? root + "decisions" : null);
  const active = records.data?.filter((d) => !d.archived) || [];
  const memories = useData<Memories>(
    id === "new" ? root + "memories?limit=1000" : null,
  );
  const snapshot = docs.data?.find((d) => d.id === code);
  const roadmap = docs.data?.find((d) => d.id === plan);
  const text = useData<Revision>(
    roadmap ? root + "documents/" + plan + "?version=" + roadmap.version : null,
  );
  const milestones = useMemo(
    () =>
      text.data?.content
        .split(/\r\n?|\n/)
        .filter((_, i) => lines.includes(i + 1)) ?? [],
    [text.data, lines],
  );
  const saved = useData<Report>(id && id !== "new" ? url + "/" + id : null);
  const issue =
    action.error ||
    history.error ||
    docs.error ||
    text.error ||
    records.error ||
    memories.error ||
    saved.error;
  const pending = useRef<{ input: string; key: string } | null>(null);
  const [guided, setGuided] = useState(false);
  async function run() {
    const params = {
      roadmap_id: plan,
      roadmap_version: roadmap?.version,
      ...(selection
        ? { selection }
        : { snapshot_id: code, snapshot_version: snapshot?.version }),
      lines,
      decision_ids: included,
      memory_ids: chosen,
    };
    const input = JSON.stringify(params);
    if (pending.current?.input !== input)
      pending.current = { input, key: crypto.randomUUID() };
    const report = await api<Report>(
      selection ? root + "repository/reviews" : url,
      "POST",
      { ...params, request_key: pending.current.key },
    );
    pending.current = null;
    go("reviews", report.id);
  }
  const [upload, setUpload] = useState<File>();
  async function addRoadmap(file: File) {
    const data = new FormData();
    data.set("document", file);
    const result = await api<{ document_id: string }>(
      root + "documents",
      "POST",
      data,
    );
    setPlan(result.document_id);
    select([]);
    setUpload(undefined);
    docs.reload();
  }
  async function sample() {
    const names = ["example-roadmap.md", "example-snapshot.txt"];
    const ids = [];
    for (const name of names) {
      const file = await fetch("/" + name);
      if (!file.ok) throw new Error("Example unavailable.");
      const data = new FormData();
      data.set("document", await file.blob(), name);
      ids.push(
        (await api<{ document_id: string }>(root + "documents", "POST", data))
          .document_id,
      );
    }
    docs.reload();
    setPlan(ids[0]);
    setCode(ids[1]);
    select([1, 2, 3]);
  }
  const report = saved.data?.report;
  const checks = useData<Checks>(
    id === "new"
      ? root + "decisions/checks"
      : report?.engineering_decisions?.length
        ? root + "decisions/checks?review_id=" + id
        : null,
  );
  const relevant =
    id === "new"
      ? included
      : report?.engineering_decisions?.map((d) => d.id) || [];
  const conflicting =
    checks.data?.conflicts.filter((group) =>
      group.ids.some((key) => relevant.includes(key)),
    ) || [];
  const options = docs.data?.map((d) => (
    <option key={d.id} value={d.id}>
      {d.name} · v{d.version}
    </option>
  ));
  return (
    <div className="stack">
      {!selection && (
        <header className="row between wrap">
          <h1>Project reviews</h1>
          {id ? (
            <button onClick={() => go("reviews")}>All reviews</button>
          ) : (
            <button className="primary" onClick={() => go("reviews", "new")}>
              <Plus />
              {preview ? "Explore code" : "New review"}
            </button>
          )}
        </header>
      )}
      {checks.error && (
        <p role="alert" className="error">
          {checks.error}
        </p>
      )}
      {(!!conflicting.length || !!checks.data?.retired.length) && (
        <div className="panel box stack">
          <strong>Check decision context</strong>
          {conflicting.map((group) => (
            <p key={group.kind + group.topic}>
              Potential conflict · {group.topic}
            </p>
          ))}
          {!!checks.data?.retired.length && (
            <p>
              {checks.data.retired.length} saved decisions have since been
              archived or removed.
            </p>
          )}
          <button className="plain" onClick={() => go("decisions")}>
            Inspect decisions
          </button>
        </div>
      )}
      {issue && (
        <p role="alert" className="error">
          {issue}
        </p>
      )}
      {!id ? (
        <>
          <p>
            Compare a roadmap with an uploaded snapshot or{" "}
            <button className="plain" onClick={() => go("repository")}>
              review a GitHub branch
            </button>
            .
          </p>
          <section className="panel">
            {!history.data ? (
              <Loading />
            ) : history.data.length ? (
              history.data.map((r) => (
                <button
                  className="listRow"
                  key={r.id}
                  onClick={() => go("reviews", r.id)}
                >
                  <BookOpenCheck />
                  <span className="clip">{r.title}</span>
                  <small>{when(r.created_at)}</small>
                  <ChevronRight />
                </button>
              ))
            ) : (
              <Empty icon={<BookOpenCheck />} title="No saved reviews">
                <p>Start with two project documents or the Nexus OS example.</p>
              </Empty>
            )}
          </section>
        </>
      ) : id === "new" ? (
        <form
          className="panel box"
          onSubmit={(e) => {
            e.preventDefault();
            if (!guided) action.run(run);
          }}
        >
          {selection ? (
            <>
              <h2>Review against a roadmap</h2>
              <div className="row wrap">
                <button
                  type="button"
                  aria-pressed={!guided}
                  className={!guided ? "primary" : ""}
                  onClick={() => setGuided(false)}
                >
                  Full files
                </button>
                <button
                  type="button"
                  aria-pressed={guided}
                  className={guided ? "primary" : ""}
                  onClick={() => setGuided(true)}
                >
                  Guided review
                </button>
              </div>
              {guided ? (
                <p>
                  Select milestones to find relevant excerpts. Preview the
                  evidence before using Gemini.
                </p>
              ) : (
                <>
                  <p>
                    Gemini will receive the selected source files, roadmap lines
                    and optional memories. Saved reports retain excerpts after
                    you disconnect.
                  </p>
                </>
              )}
              {prior &&
                docs.data &&
                (docs.data.some(
                  (doc) =>
                    doc.id === prior.roadmap.id &&
                    doc.version === prior.roadmap.version,
                ) ? (
                  <button
                    type="button"
                    onClick={() => {
                      setPlan(prior.roadmap.id);
                      select(prior.findings.map((f) => f.line));
                    }}
                  >
                    Reuse roadmap selection
                  </button>
                ) : (
                  <small>
                    Earlier roadmap changed or was removed. Choose the current
                    milestones below.
                  </small>
                ))}
              <details open={docs.data?.length === 0}>
                <summary>Upload a roadmap here</summary>
                <div className="stack">
                  <label>
                    Roadmap file
                    <input
                      key={plan}
                      type="file"
                      accept=".md,.txt"
                      onChange={(e) => setUpload(e.target.files?.[0])}
                    />
                  </label>
                  <small>
                    Uploading indexes the full document with Gemini and uses API
                    quota.
                  </small>
                  <button
                    type="button"
                    disabled={!upload || action.busy}
                    onClick={() =>
                      upload && action.run(() => addRoadmap(upload))
                    }
                  >
                    Upload roadmap
                  </button>
                </div>
              </details>
            </>
          ) : (
            <>
              <div className="row between wrap">
                <h2>Select evidence</h2>
                <button
                  type="button"
                  disabled={action.busy}
                  onClick={() => action.run(sample)}
                >
                  Load Nexus example
                </button>
              </div>
              <p>
                Use two{" "}
                <button
                  className="inline"
                  type="button"
                  onClick={() => go("documents")}
                >
                  uploaded documents
                </button>{" "}
                or add the example roadmap and code excerpts from Nexus v1.1.0.
                Loading the example indexes both files in this project.
              </p>
            </>
          )}
          <label>
            Roadmap
            <select
              value={plan}
              onChange={(e) => {
                setPlan(e.target.value);
                select([]);
              }}
            >
              <option value="">Choose a document</option>
              {options}
            </select>
          </label>
          {!selection && (
            <label>
              Implementation snapshot
              <select value={code} onChange={(e) => setCode(e.target.value)}>
                <option value="">Choose a different document</option>
                {options}
              </select>
            </label>
          )}
          {text.data && (
            <fieldset>
              <legend>Roadmap lines · {lines.length}/8</legend>
              <small>
                Optional dependencies use IDs like [AUTH] Sign in and [UI]
                Dashboard [depends: AUTH]. Select prerequisites too.
              </small>
              <div>
                {text.data.content.split(/\r\n?|\n/).map(
                  (item, i) =>
                    item.trim() && (
                      <label key={i}>
                        <input
                          type="checkbox"
                          checked={lines.includes(i + 1)}
                          disabled={lines.length >= 8 && !lines.includes(i + 1)}
                          onChange={(e) =>
                            select(
                              e.target.checked
                                ? [...lines, i + 1]
                                : lines.filter((n) => n !== i + 1),
                            )
                          }
                        />
                        <span>
                          {i + 1}. {item}
                        </span>
                      </label>
                    ),
                )}
              </div>
            </fieldset>
          )}
          {!guided &&
            selection &&
            discovery &&
            text.data &&
            lines.length > 0 && (
              <Suggestions
                {...discovery}
                selected={selection.paths}
                milestones={milestones}
              />
            )}
          {active.length > 0 && (
            <fieldset>
              <legend>Engineering decisions · {included.length}/5</legend>
              <div>
                {active.map((d) => (
                  <label key={d.id}>
                    <input
                      type="checkbox"
                      checked={included.includes(d.id)}
                      disabled={
                        !included.includes(d.id) && included.length >= 5
                      }
                      onChange={(e) =>
                        include(
                          e.target.checked
                            ? [...included, d.id]
                            : included.filter((x) => x !== d.id),
                        )
                      }
                    />
                    <span>
                      {d.statement}{" "}
                      {d.rationale && <small>· {d.rationale}</small>}
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          {!!memories.data?.total && (
            <fieldset>
              <legend>Include project memories · {chosen.length}/5</legend>
              <div>
                {memories.data.memories.map((m) => (
                  <label key={m.id}>
                    <input
                      type="checkbox"
                      checked={chosen.includes(m.id)}
                      disabled={chosen.length >= 5 && !chosen.includes(m.id)}
                      onChange={(e) =>
                        choose(
                          e.target.checked
                            ? [...chosen, m.id]
                            : chosen.filter((n) => n !== m.id),
                        )
                      }
                    />
                    <span>{m.content}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          {guided && selection && discovery ? (
            roadmap && text.data && lines.length ? (
              <Guided
                key={JSON.stringify([
                  selection,
                  plan,
                  roadmap.version,
                  lines,
                  included,
                  chosen,
                ])}
                root={root}
                go={go}
                selection={selection}
                files={discovery.files}
                goals={milestones}
                scope={{
                  roadmap_id: plan,
                  roadmap_version: roadmap.version,
                  lines,
                  decision_ids: included,
                  memory_ids: chosen,
                }}
              />
            ) : (
              <small>Choose at least one roadmap line to begin.</small>
            )
          ) : (
            <>
              <small>
                Only the selected evidence goes to the model. Reports retain
                cited lines and selected memories after source deletion.
              </small>
              <button
                className="primary"
                disabled={
                  action.busy ||
                  !text.data ||
                  (selection ? !selection.paths.length : !snapshot) ||
                  !lines.length ||
                  (!selection && plan === code)
                }
              >
                {action.busy
                  ? "Processing sources…"
                  : action.error && pending.current
                    ? "Retry review"
                    : "Run review"}
                <ArrowRight />
              </button>
            </>
          )}
        </form>
      ) : report && saved.data ? (
        <>
          <section className="panel box stack">
            <div className="row between wrap">
              <h2>
                {report.sample && "Sample data · "}
                {report.roadmap.name} · v{report.roadmap.version}
              </h2>
              {report.snapshot.sha && (
                <button onClick={() => go("repository", saved.data!.id)}>
                  Review branch again
                </button>
              )}
              <button
                className="primary"
                onClick={() => go("reviews", "plan-" + id)}
              >
                Implementation plan <ArrowRight />
              </button>
              <button onClick={() => go("pilot", id)}>Evaluate review</button>
              <button onClick={() => download(saved.data!)}>
                <Download />
                Export Markdown
              </button>
            </div>
            <p>
              {report.snapshot.sha ? (
                <>
                  <strong>
                    {report.snapshot.name} · {report.snapshot.branch}
                  </strong>{" "}
                  <a
                    className="revision"
                    target="_blank"
                    rel="noreferrer"
                    href={`https://github.com/${report.snapshot.name}/commit/${report.snapshot.sha}`}
                  >
                    {report.snapshot.sha.slice(0, 12)}
                  </a>
                  <br />
                  Files reviewed · {report.snapshot.paths?.join(", ")}
                  <br />
                </>
              ) : (
                `Compared with ${report.snapshot.name} v${report.snapshot.version} · `
              )}
              {when(saved.data.created_at)}
            </p>
            <small>
              Limited to the supplied snapshot. Check the cited lines before
              accepting recommendations.
            </small>
            {report.engineering_decisions?.map((d) => (
              <p key={d.id}>
                <strong>Decision · {d.statement}</strong> {d.rationale}
              </p>
            ))}
            {report.decisions.map((m, i) => (
              <p key={i}>Memory · {m}</p>
            ))}
          </section>
          {report.guidance && (
            <section className="panel box stack guided">
              <div className="eyebrow">Guided review · excerpts only</div>
              <h2>
                {report.guidance.line_count} lines across{" "}
                {report.snapshot.paths?.length} files
              </h2>
              <p>
                Indexed {report.guidance.indexed} of {report.guidance.eligible}{" "}
                eligible files. {report.guidance.unresolved} unresolved relative
                imports. {report.guidance.skipped_lines} long lines skipped.
              </p>
              {!!report.guidance.withheld?.length && (
                <strong>
                  Evidence check · marked unknown on{" "}
                  {report.guidance.withheld.map((n) => "L" + n).join(", ")}
                </strong>
              )}
              {report.guidance.matches.map((m) => (
                <small key={m.line}>
                  L{m.line} ·{" "}
                  {m.direct
                    ? "Source match"
                    : m.paths.length
                      ? "Path match only"
                      : "No match"}{" "}
                  {m.paths.join(", ")}
                </small>
              ))}
            </section>
          )}
          {report.reassessment && (
            <p className="panel box">
              Focused reassessment · {report.findings.length} of{" "}
              {report.reassessment.previous_count} previous lines reviewed.
              Other lines were not checked.{" "}
              <button
                className="plain"
                onClick={() => go("reviews", report.reassessment!.baseline)}
              >
                Open source review
              </button>
            </p>
          )}
          {report.snapshot.sha && (
            <Changes root={root} item={saved.data} go={go} />
          )}
          <Comparison
            root={root}
            id={id}
            go={go}
            draft={draft}
            feedback={JSON.stringify(
              report.findings.map((f) => [f.decision, f.note]),
            )}
          />
          {!preview && <Discussion url={url + "/" + id} />}
          {report.findings.map((f) => (
            <Row
              key={f.line}
              row={f}
              url={url + "/" + id}
              reload={saved.reload}
            />
          ))}
          <button
            className="danger"
            onClick={() =>
              confirm("Delete the saved review?") &&
              action.run(async () => {
                await api(url + "/" + id, "DELETE");
                go("reviews");
              })
            }
          >
            <Trash2 />
            Delete review
          </button>
        </>
      ) : (
        !issue && <Loading />
      )}
    </div>
  );
}
