import { Download } from "lucide-react";
import { useData } from "./api";
import type { Health } from "./project-health";
import { Modal } from "./ui";

type Point = { revision: string; created_at: string; roadmap_version: number };
type Report = { start: string; end: string; count: number } & (
  | {
      current?: never;
    }
  | {
      current: Point;
      baseline: Point | null;
      matched: number;
      source: string;
      branch: string | null;
      roadmap: string;
      health: Health;
      totals: Record<string, number>;
      changes: {
        kind: string;
        milestone: string;
        before: string | null;
        after: string | null;
      }[];
      actions: { line: number; next_step: string }[];
    }
);

const utc = (value: string) => value.slice(0, 19).replace("T", " ") + " UTC";
const describe = (p: Point) =>
  `${utc(p.created_at)} · roadmap v${p.roadmap_version} · ${p.revision}`;
const clean = (text: string) => text.replace(/\s+/g, " ").trim();

function renderReport(d: Report) {
  const dates = utc(d.start) + " to " + utc(d.end);
  if (!d.current) return dates + "\n\nNo reviews saved in the last seven days.";
  const h = d.health;
  return [
    (h.sample ? "SAMPLE · " : "") + "Weekly progress and risks",
    dates,
    "",
    `${d.count} reviews saved · ${d.matched} for this roadmap and source`,
    [d.roadmap, d.source, d.branch]
      .filter(Boolean)
      .map((x) => clean(x!))
      .join(" · "),
    "Latest · " + describe(d.current),
    d.baseline
      ? "Baseline · " + describe(d.baseline)
      : "No comparable baseline.",
    "",
    "Progress",
    ...(d.baseline
      ? [
          "Changes between saved reviews. Work may predate this week.",
          Object.entries(d.totals)
            .map(([key, n]) => n + " " + key)
            .join(" · "),
          ...d.changes.map(
            (c) =>
              `• ${c.kind} · ${clean(c.milestone)} (${c.before || "—"} → ${c.after || "—"})`,
          ),
        ]
      : ["Save another review of this roadmap and source to compare."]),
    "",
    "Risks · " + h.status,
    ...h.signals.map((signal) => "• " + signal),
    `${h.ready} ready · ${h.waiting} waiting · ${h.blocked} blocked`,
    "",
    "Next steps",
    ...(d.actions.length
      ? d.actions.map((a) => `• L${a.line} · ${clean(a.next_step)}`)
      : ["No ready tasks in this review."]),
    "",
    "Based on saved reviews and current project decisions. No live repository check.",
  ].join("\n");
}

function download(data: Report) {
  const url = URL.createObjectURL(
    new Blob([renderReport(data) + "\n"], { type: "text/plain;charset=utf-8" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = "weekly-" + data.end.slice(0, 10) + ".txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Weekly({ root, close }: { root: string; close: () => void }) {
  const { data, error, reload } = useData<Report>(root + "reviews/weekly");
  return (
    <Modal title="Weekly report" close={close}>
      <div className="stack">
        {error ? (
          <div role="alert">
            {error} <button onClick={reload}>Retry</button>
          </div>
        ) : data ? (
          <>
            <div className="weeklyReport">{renderReport(data)}</div>
            {data.current && (
              <>
                <small>
                  Includes project names, milestones and suggested work. Review
                  before sharing.
                </small>
                <button onClick={() => download(data)}>
                  <Download /> Download text
                </button>
              </>
            )}
          </>
        ) : (
          <small role="status">Reading saved reviews…</small>
        )}
      </div>
    </Modal>
  );
}
