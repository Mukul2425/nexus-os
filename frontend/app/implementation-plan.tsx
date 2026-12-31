import { downloadPlan } from "./plan-export";
import { ArrowLeft, Download } from "lucide-react";
import { useData, type SectionProps } from "./api";
import type { Action } from "./continuity";
import { Loading } from "./ui";

type Task = Action & {
  stage: number | null;
  status: string;
  needs: number[];
  blockers: string[];
  references: {
    line: number;
    path?: string;
    source_line?: number;
    url?: string;
  }[];
};

export type Plan = {
  tasks: Task[];
  id: string;
  title: string;
  sample: boolean;
  roadmap: string;
  version: number;
  source: string;
  revision: string;
  total: number | null;
  skipped: number[];
  nodes: {
    line: number;
    tag: string | null;
    needs: number[];
    issues: string[];
  }[];
  gaps: { line: number; kind: string; detail: string }[];
  imports: { source: string; line: number; target: string }[];
};

export default function ImplementationPlan({
  root,
  id,
  go,
  draft,
}: SectionProps) {
  const { data, error, reload } = useData<Plan>(
    root + "reviews/" + id + "/plan",
  );
  if (error)
    return (
      <div role="alert" className="error">
        {error}
        <button onClick={reload}>Retry</button>
        <button onClick={() => go("reviews")}>All reviews</button>
      </div>
    );
  if (!data) return <Loading />;
  const ready = data.tasks.filter((t) => t.stage === 1).length;
  const blocked = data.tasks.filter((t) => t.stage === null).length;
  const edges = data.nodes.filter((n) => n.needs.length);
  return (
    <div className="stack planView">
      <div className="row between wrap">
        <h1>Implementation plan</h1>
        <button onClick={() => go("reviews", id)}>
          <ArrowLeft /> Back to review
        </button>
      </div>
      <section className="panel box stack discovery">
        <div>
          <div className="eyebrow">
            {data.sample ? "Sample review" : "Saved review"}
          </div>
          <h2>
            {data.roadmap} · v{data.version}
          </h2>
          <p>
            {data.source} · {data.revision.slice(0, 12)}
          </p>
        </div>
        <div className="row wrap">
          <span className="badge">{ready} ready</span>
          <span className="badge partial">
            {data.tasks.length - ready - blocked} waiting
          </span>
          <span className="badge unknown">{blocked} blocked</span>
        </div>
        <div className="row wrap">
          <button onClick={() => downloadPlan(data, "md")}>
            <Download /> Plan Markdown
          </button>
          <button onClick={() => downloadPlan(data, "json")}>
            <Download /> Plan JSON
          </button>
        </div>
        <small>
          Exports contain project names, findings and source references. Review
          notes and evidence snippets are omitted. Check the contents before
          sharing.
        </small>
      </section>
      <section className="stack">
        <h2>Work sequence</h2>
        {!data.tasks.length && (
          <p>All reviewed findings are implemented or dismissed.</p>
        )}
        {data.tasks.map((task, i) => (
          <div className="stack" key={task.line}>
            {(i === 0 || data.tasks[i - 1].stage !== task.stage) && (
              <div className="eyebrow">
                {task.stage === null
                  ? "Blocked · resolve prerequisites"
                  : "Stage " +
                    task.stage +
                    (task.stage === 1 ? " · Ready" : " · Waiting")}
              </div>
            )}
            <article className="panel box stack">
              <div className="row between wrap">
                <span className="badge">
                  L{task.line} · {task.priority}
                </span>
                {!!task.needs.length && (
                  <small>
                    Requires {task.needs.map((l) => "L" + l).join(", ")}
                  </small>
                )}
              </div>
              <h3>{task.milestone}</h3>
              {!!task.blockers.length && (
                <p className="error">{task.blockers.join(" · ")}</p>
              )}
              <p>{task.next_step}</p>
              <div>
                <strong>Acceptance test</strong>
                <p>{task.acceptance}</p>
              </div>
              {task.note && <p>Review note · {task.note}</p>}
              <div className="row wrap">
                {task.stage === 1 && (
                  <button className="primary" onClick={() => draft(task)}>
                    Draft task
                  </button>
                )}
                {task.references.map((ref) =>
                  ref.url ? (
                    <a
                      key={ref.line}
                      className="revision"
                      target="_blank"
                      rel="noreferrer"
                      href={ref.url}
                    >
                      {ref.path} · L{ref.source_line}
                    </a>
                  ) : (
                    <small key={ref.line}>Snapshot L{ref.line}</small>
                  ),
                )}
              </div>
            </article>
          </div>
        ))}
      </section>
      <section className="panel box stack">
        <h2>Coverage and gaps</h2>
        <p>
          {data.nodes.length}{" "}
          {data.total === null
            ? "reviewed lines · Original size unavailable"
            : "of " + data.total + " nonempty roadmap lines reviewed"}
        </p>
        {data.total !== null && (
          <progress
            aria-label="Reviewed roadmap lines"
            value={data.nodes.length}
            max={data.total}
          />
        )}
        {!!data.skipped.length && (
          <p>
            Outside this review · {data.skipped.map((l) => "L" + l).join(", ")}
            {data.total! > data.nodes.length + data.skipped.length && " …"} ·
            Check whether these lines contain requirements.
          </p>
        )}
        {!data.gaps.length && <p>No gaps flagged in the reviewed lines.</p>}
        {data.gaps.map((g, i) => (
          <div className="row wrap" key={i}>
            <span className="badge">
              L{g.line} · {g.kind}
            </span>
            <span>{g.detail}</span>
          </div>
        ))}
      </section>
      <section className="panel box stack">
        <h2>Dependencies</h2>
        {edges.map((n) => (
          <p key={n.line}>
            L{n.line} requires {n.needs.map((l) => "L" + l).join(", ")}
          </p>
        ))}
        {!edges.length && (
          <p>
            No milestone links resolved. Tag prerequisite lines in your roadmap,
            then use a reference such as [depends: AUTH].
          </p>
        )}
        {!!data.imports.length && (
          <strong>Possible imports between selected files</strong>
        )}
        {data.imports.map((edge, i) => (
          <p key={i}>
            {edge.source} · L{edge.line} → {edge.target}
          </p>
        ))}
      </section>
    </div>
  );
}
