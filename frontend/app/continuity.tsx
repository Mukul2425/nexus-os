import { useState } from "react";
import { ArrowRight, GitCompare } from "lucide-react";
import { useData, type SectionProps } from "./api";
import { when } from "./ui";

type Revision = {
  id: string;
  revision: string;
  roadmap_version: number;
  created_at: string;
};
type Change = {
  line: number | null;
  previous_line: number | null;
  milestone: string;
  kind: string;
  before: string | null;
  after: string | null;
};
type ComparisonResult = {
  baseline: Revision | null;
  current: Revision;
  choices: Revision[];
  files_changed: boolean;
  same_revision: boolean;
  changes: Change[];
};
export function Comparison({
  root,
  id,
  go,
}: Pick<SectionProps, "root" | "id" | "go">) {
  const [baseline, choose] = useState("");
  const { data, error } = useData<ComparisonResult>(
    root +
      "reviews/" +
      id +
      "/comparison" +
      (baseline ? "?baseline=" + baseline : ""),
  );
  if (error)
    return (
      <p className="error">
        {error} <button onClick={() => choose("")}>Reset comparison</button>
      </p>
    );
  if (!data?.baseline) return null;
  const prior = data.baseline;
  return (
    <section className="panel box stack">
      <div className="row between wrap">
        <h2 className="row">
          <GitCompare />
          Changes since review
        </h2>
        <button onClick={() => go("reviews", prior.id)}>
          Open earlier review
        </button>
      </div>
      <label>
        Compare with
        <select value={prior.id} onChange={(e) => choose(e.target.value)}>
          {data.choices.map((r, i) => (
            <option value={r.id} key={r.id}>
              {i === 0 ? "Previous · " : ""}
              {r.revision.slice(0, 10)} · roadmap v{r.roadmap_version} ·{" "}
              {when(r.created_at)} · {r.id.slice(0, 6)}
            </option>
          ))}
        </select>
      </label>
      <small>
        {data.files_changed
          ? "File selection changed. Check coverage before drawing conclusions."
          : data.same_revision
            ? "Same revision. Differences reflect a new assessment."
            : "Status changes are based on selected evidence. Verify possible regressions in the source."}
      </small>
      <div>
        {data.changes.map((r, i) => (
          <button
            type="button"
            className="delta"
            key={i}
            onClick={() =>
              r.line
                ? document.getElementById("finding-" + r.line)?.scrollIntoView()
                : go("reviews", prior.id)
            }
          >
            <span>{r.milestone}</span>
            <span className="row muted">
              {r.before || "—"}
              <ArrowRight />
              {r.after || "—"}
            </span>
            <span
              className={
                "badge " +
                (r.kind === "possible regression"
                  ? "missing"
                  : r.kind === "completed" || r.kind === "improved"
                    ? ""
                    : "unknown")
              }
            >
              {r.kind}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
