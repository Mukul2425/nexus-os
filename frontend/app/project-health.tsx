import { Activity, ArrowUpRight } from "lucide-react";
import type { SectionProps } from "./api";

export type Health = {
  status: string; ready: number; waiting: number; blocked: number;
  age_days: number; evidence: number; signals: string[]; sample: boolean;
};

export function ProjectHealth({health, go, review}: {
  health: Health; go: SectionProps["go"]; review: string;
}) {
  const counts = [
    ["Ready", health.ready], ["Waiting", health.waiting],
    ["Blocked", health.blocked], ["Evidence gaps", health.evidence],
  ] as const;
  return <section className="panel box stack healthCard">
    <div className="row between wrap">
      <div>
        <div className="eyebrow">Project health · {health.sample ? "Sample" : "Latest saved scope"}</div>
        <h2 className="row"><Activity />{health.status}</h2>
      </div>
      <button onClick={() => go("reviews", "plan-"+review)}>View plan <ArrowUpRight /></button>
    </div>
    <div className="healthCounts">{counts.map(([key,n]) =>
      <div key={key}><strong>{n}</strong><span>{key}</span></div>
    )}</div>
    {!!health.signals.length && <div className="row wrap">{health.signals.map(text => <span key={text} className="badge unknown">{text}</span>)}</div>}
    <small>Review age · {health.age_days ? health.age_days + (health.age_days === 1 ? " day" : " days") : "Under a day"} · Includes active project decisions. No live branch check.</small>
  </section>;
}
