import { Download } from "lucide-react";
import { useData } from "./api";
import { Loading } from "./ui";

type Counts = Record<string, number>;
type Metrics = {
  evaluations: number;
  reviews: number;
  excluded_samples: number;
  evidence: Counts;
  ratings: Counts;
  decisions: Counts;
  memories: Counts;
  pairs: number;
  median_saved_pct: number | null;
  actions_reported: number;
  later_review_with_action_14d: boolean;
};

function download(metrics: Metrics) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(metrics, null, 2)], { type: "application/json" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = "pilot-summary.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function breakdown(counts: Counts) {
  return (
    Object.entries(counts)
      .map(([key, count]) => count + " " + key)
      .join(" · ") || "No responses yet"
  );
}

export default function PilotResults({ url }: { url: string }) {
  const { data, error, reload } = useData<Metrics>(url + "/pilot-summary");
  if (error)
    return (
      <div role="alert" className="error">
        {error} <button onClick={reload}>Retry</button>
      </div>
    );
  if (!data) return <Loading />;
  const checked = Object.values(data.evidence).reduce((a, b) => a + b, 0);
  const supported = data.evidence.supported || 0;
  const saved = data.median_saved_pct;
  return (
    <section className="panel box stack pilotResults">
      <div className="row between wrap">
        <div>
          <div className="eyebrow">This project · Self-reported</div>
          <h2>Pilot results</h2>
        </div>
        <button onClick={() => download(data)}>
          <Download /> Export summary
        </button>
      </div>
      <div className="pilotStats">
        <div>
          <span>Evaluated</span>
          <strong>
            {data.evaluations} / {data.reviews}
          </strong>
          <small>{breakdown(data.ratings)}</small>
        </div>
        <div>
          <span>Evidence supported</span>
          <strong>{checked ? supported + " / " + checked : "—"}</strong>
          <small>{breakdown(data.evidence)}</small>
        </div>
        <div>
          <span>
            {saved !== null && saved < 0
              ? "Median extra time"
              : "Median time saved"}
          </span>
          <strong>{saved === null ? "—" : Math.abs(saved) + "%"}</strong>
          <small>
            {data.pairs} paired {data.pairs === 1 ? "review" : "reviews"}
          </small>
        </div>
      </div>
      <div className="pilotDetails">
        <div>
          <strong>Engineering decisions</strong>
          <p>{breakdown(data.decisions)}</p>
        </div>
        <div>
          <strong>Project memories</strong>
          <p>{breakdown(data.memories)}</p>
        </div>
        <div>
          <strong>
            Acted on {data.actions_reported}{" "}
            {data.actions_reported === 1 ? "review" : "reviews"}
          </strong>
          <p>
            {data.later_review_with_action_14d
              ? "Action reported on a return review within 14 days"
              : "No return action recorded within 14 days"}
          </p>
        </div>
      </div>
      <small>
        Only checked findings count toward evidence results. Excluded sample
        reviews · {data.excluded_samples}. The JSON summary omits names, notes,
        identifiers and code.
      </small>
    </section>
  );
}
