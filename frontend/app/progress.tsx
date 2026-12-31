import {
  ArrowUpRight,
  ChartNoAxesColumn,
  ChevronRight,
  Plus,
} from "lucide-react";
import { useData, type SectionProps } from "./api";
import { type Action } from "./continuity";
import { when } from "./ui";
import { ProjectHealth, type Health } from "./project-health";
import Landscape from "./landscape";

const states = ["implemented", "partial", "missing", "unknown"] as const;
type State = (typeof states)[number];
type Point = {
  id: string;
  revision: string;
  created_at: string;
  total: number;
  counts: Partial<Record<State, number>>;
};
type Progress = {
  health: Health;
  trend: Point[];
  source: string;
  branch?: string;
  roadmap: string;
  actions: Action[];
  decisions: number;
  totals: Record<string, number>;
};

function Bar({ point }: { point: Point }) {
  return (
    <div
      className="distribution"
      role="img"
      aria-label={states
        .map((s) => (point.counts[s] || 0) + " " + s)
        .join(", ")}
    >
      {states.map((s) =>
        point.counts[s] ? (
          <span key={s} className={s} style={{ flex: point.counts[s] }} />
        ) : null,
      )}
    </div>
  );
}

export default function ProgressPanel({
  root,
  go,
  draft,
  preview,
}: SectionProps) {
  const { data, error, reload } = useData<Progress | null>(
    root + "reviews/progress",
  );
  if (error)
    return (
      <div className="error" role="alert">
        {error}
        <button onClick={reload}>Retry</button>
      </div>
    );
  if (data === undefined) return <small role="status">Loading progress…</small>;
  if (!data)
    return (
      <div className="hero">
        <Landscape />
        <div>
          <div className="eyebrow">Project workspace</div>
          <h2>
            {preview ? "Find evidence in public code" : "Review your progress"}
          </h2>
          <button onClick={() => go("reviews", "new")}>
            {preview ? "Explore code" : "New review"} <ArrowUpRight />
          </button>
        </div>
      </div>
    );
  const latest = data.trend[0];
  return (
    <div className="stack">
      <section className="panel box stack progress">
        <div className="row between wrap">
          <div>
            <div className="eyebrow">Latest review</div>
            <h2>{data.roadmap}</h2>
          </div>
          <div className="row wrap">
            <button onClick={() => go("reviews", latest.id)}>
              Open review <ArrowUpRight />
            </button>
            <button onClick={() => go("reviews", "new")}>
              <Plus />
              {preview ? "Explore code" : "New review"}
            </button>
          </div>
        </div>
        <div className="row wrap muted">
          {data.source} {data.branch && " · " + data.branch}
          <code>{latest.revision.slice(0, 10)}</code> ·{" "}
          {when(latest.created_at)}
        </div>
        <div>
          <strong className="score">
            {latest.counts.implemented || 0} <span>/ {latest.total}</span>
          </strong>{" "}
          reviewed milestones implemented
        </div>
        <Bar point={latest} />
        <div className="legend">
          {states.map((s) => (
            <span key={s}>
              <i className={s} />
              {latest.counts[s] || 0} {s}
            </span>
          ))}
        </div>
        {data.trend.length > 1 && (
          <p>
            Since the previous review ·{" "}
            {Object.entries(data.totals)
              .map(
                ([label, n]) =>
                  n +
                  " " +
                  label +
                  (label === "possible regression" && n > 1 ? "s" : ""),
              )
              .join(" · ")}
          </p>
        )}
      </section>
      <ProjectHealth
        root={root}
        health={data.health}
        go={go}
        review={latest.id}
      />
      <div className="insights">
        <section className="panel box stack">
          <div className="row between wrap">
            <h2>Next actions</h2>
            <button className="plain" onClick={() => go("decisions")}>
              {data.decisions} active decision{data.decisions === 1 ? "" : "s"}
            </button>
          </div>
          {data.actions.length ? (
            data.actions.map((a, i) => (
              <button
                key={a.line}
                className="priority"
                title="Draft task"
                onClick={() => draft(a)}
              >
                <span className="avatar">{i + 1}</span>
                <span>
                  <small>
                    {a.priority} · L{a.line}
                  </small>
                  {a.next_step}
                </span>
                <ArrowUpRight />
              </button>
            ))
          ) : (
            <button
              className="plain"
              onClick={() => go("reviews", "plan-" + latest.id)}
            >
              No ready tasks · Check implementation plan
            </button>
          )}
        </section>
        <section className="panel box stack">
          <h2 className="row">
            <ChartNoAxesColumn />
            Review history
          </h2>
          <small>
            Up to six reviews of this roadmap and source. Each count covers only
            the selected milestones.
          </small>
          {data.trend.map((point, i) => (
            <button
              className="trend"
              key={point.id}
              onClick={() => go("reviews", point.id)}
            >
              <span>
                <strong>
                  {i === 0 ? "Latest" : point.revision.slice(0, 8)}
                </strong>
                <small>{when(point.created_at)}</small>
              </span>
              <Bar point={point} />
              <span>
                {point.counts.implemented || 0}/{point.total}
              </span>
              <ChevronRight />
            </button>
          ))}
        </section>
      </div>
    </div>
  );
}
