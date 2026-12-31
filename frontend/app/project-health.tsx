import { useState } from "react";
import { Weekly } from "./weekly";
import { Activity, ArrowUpRight } from "lucide-react";
import type { SectionProps } from "./api";

export type Health = {
  status: string;
  ready: number;
  waiting: number;
  blocked: number;
  age_days: number;
  evidence: number;
  signals: string[];
  sample: boolean;
};

export function ProjectHealth({
  root,
  health,
  go,
  review,
}: {
  root: string;
  health: Health;
  go: SectionProps["go"];
  review: string;
}) {
  const [weekly, setWeekly] = useState(false);
  const counts = [
    ["Ready", health.ready],
    ["Waiting", health.waiting],
    ["Blocked", health.blocked],
    ["Evidence gaps", health.evidence],
  ] as const;
  return (
    <section className="panel box stack healthCard">
      <div className="row between wrap">
        <div>
          <div className="eyebrow">
            Project health · {health.sample ? "Sample" : "Latest saved scope"}
          </div>
          <h2 className="row">
            <Activity />
            {health.status}
          </h2>
        </div>
        <div className="row wrap">
          <button onClick={() => setWeekly(true)}>Weekly report</button>
          <button onClick={() => go("reviews", "plan-" + review)}>
            View plan <ArrowUpRight />
          </button>
        </div>
      </div>
      {weekly && <Weekly root={root} close={() => setWeekly(false)} />}
      <div className="healthCounts">
        {counts.map(([key, n]) => (
          <div key={key}>
            <strong>{n}</strong>
            <span>{key}</span>
          </div>
        ))}
      </div>
      {!!health.signals.length && (
        <div className="row wrap">
          {health.signals.map((text) => (
            <span key={text} className="badge unknown">
              {text}
            </span>
          ))}
        </div>
      )}
      <small>
        Review age ·{" "}
        {health.age_days
          ? health.age_days + (health.age_days === 1 ? " day" : " days")
          : "Under a day"}{" "}
        · Includes active project decisions. No live branch check.
      </small>
    </section>
  );
}
