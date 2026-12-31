import { ArrowLeft } from "lucide-react";
import { useData, type SectionProps } from "./api";
import { Loading } from "./ui";

type Plan = {
  id: string; title: string; sample: boolean; roadmap: string; version: number;
  source: string; revision: string; total: number | null; skipped: number[];
  nodes: { line: number; tag: string | null; needs: number[]; issues: string[] }[];
  gaps: { line: number; kind: string; detail: string }[];
  imports: { source: string; line: number; target: string }[];
};

export default function ImplementationPlan({root,id,go,draft}: SectionProps) {
  const {data, error, reload} = useData<Plan>(root + "reviews/" + id + "/plan");
  if (error) return <div role="alert" className="error">{error}<button onClick={reload}>Retry</button>
    <button onClick={() => go("reviews")}>All reviews</button></div>;
  if (!data) return <Loading />;
  const edges = data.nodes.filter(n => n.needs.length);
  return (
    <div className="stack planView">
      <div className="row between wrap">
        <h1>Implementation plan</h1>
        <button onClick={() => go("reviews",id)}><ArrowLeft/> Back to review</button>
      </div>
      <section className="panel box stack discovery">
        <div>
          <div className="eyebrow">{data.sample ? "Sample review" : "Saved review"}</div>
          <h2>{data.roadmap} · v{data.version}</h2>
          <p>{data.source} · {data.revision.slice(0,12)}</p>
        </div>
        <p>Based on the saved selection. No live files or test results were queried.</p>
      </section>
      <section className="panel box stack">
        <h2>Coverage and gaps</h2>
        <p>{data.nodes.length} {data.total === null ? "reviewed lines · Original size unavailable" : "of " + data.total + " nonempty roadmap lines reviewed"}</p>
        {data.total !== null && <progress aria-label="Reviewed roadmap lines" value={data.nodes.length} max={data.total} />}
        {!!data.skipped.length && <p>Outside this review · {data.skipped.map(l => "L"+l).join(", ")}
          {data.total! > data.nodes.length + data.skipped.length && " …"} · Check whether these lines contain requirements.</p>}
        {!data.gaps.length && <p>No gaps flagged in the reviewed lines.</p>}
        {data.gaps.map((g,i) => <div className="row wrap" key={i}>
          <span className="badge">L{g.line} · {g.kind}</span><span>{g.detail}</span>
        </div>)}
      </section>
      <section className="panel box stack">
        <h2>Dependencies</h2>
        {edges.map(n => <p key={n.line}>L{n.line} requires {n.needs.map(l => "L"+l).join(", ")}</p>)}
        {!edges.length && <p>No milestone links resolved. Tag prerequisite lines in your roadmap, then use a reference such as [depends: AUTH].</p>}
        {!!data.imports.length && <strong>Possible imports between selected files</strong>}
        {data.imports.map((edge,i) => <p key={i}>{edge.source} · L{edge.line} → {edge.target}</p>)}
      </section>
    </div>
  );
}
