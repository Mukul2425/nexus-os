import {
  ArrowUpRight,
  ChevronRight,
  ClipboardCheck,
  Trash2,
} from "lucide-react";
import { api, useAction, useData, type SectionProps } from "./api";
import { Loading, when } from "./ui";
import PilotResults from "./pilot-results";
import type { Report } from "./reviews";

type Observation = {
  rating: string;
  usual_minutes: number | null;
  nexus_minutes: number | null;
  acted: boolean;
  note: string;
  evidence: Record<string, string>;
  context: Record<string, string>;
};

type Summary = Pick<Report, "title" | "id" | "created_at"> & {
  evaluated: boolean;
};

export default function Pilot({ root, id, go }: SectionProps) {
  const url = root + "reviews";
  const index = useData<Summary[]>(!id ? url : null);
  const saved = useData<Report>(id ? url + "/" + id : null);
  const path = url + "/" + id + "/pilot";
  const feedback = useData<Observation | null>(id ? path : null);
  const context = [
    ...(saved.data?.report.engineering_decisions || []).map((d) => ({
      key: "decision-" + d.id,
      kind: "Decision",
      text: d.statement,
      detail: d.rationale,
    })),
    ...(saved.data?.report.decisions || []).map((text, i) => ({
      key: "memory-" + i,
      kind: "Memory",
      text,
      detail: "",
    })),
  ];
  const prior = useData<{ id: string; steps: Record<string, string> } | null>(
    context.length ? path + "/baseline" : null,
  );
  const action = useAction();
  const issue = index.error || saved.error || feedback.error;
  const item = saved.data;
  function finish() {
    go("pilot");
  }
  return (
    <div className="stack">
      <header className="row between wrap">
        <h1>{id ? "Evaluate review" : "Private pilot"}</h1>
        {id && <button onClick={finish}>Pilot overview</button>}
      </header>
      {issue && (
        <p role="alert" className="error">
          {issue}
        </p>
      )}
      {!id ? (
        <>
          <section className="panel box stack">
            <div className="eyebrow">Getting started</div>
            <h2>Does Nexus help you choose the next task?</h2>
            <p>
              Time a review with your usual tools. Then try Nexus on a
              comparable change. Include the time you spend checking evidence
              and correcting mistakes.
            </p>
            <div className="row between wrap">
              <small>
                Optional feedback stays in this project and is excluded from AI
                prompts.
              </small>
              <button className="primary" onClick={() => go("reviews", "new")}>
                New review <ArrowUpRight />
              </button>
            </div>
          </section>
          <PilotResults url={url} />
          <section className="panel">
            <header>
              <h2>Choose a review to evaluate</h2>
            </header>
            {!index.data ? (
              !issue && <Loading />
            ) : !index.data.length ? (
              <p className="box">
                Save your first review to start collecting feedback.
              </p>
            ) : (
              index.data.map((r) => (
                <button
                  key={r.id}
                  className="listRow"
                  onClick={() => go("pilot", r.id)}
                >
                  <ClipboardCheck />
                  <span className="clip">{r.title}</span>
                  <small>
                    {r.evaluated && "Evaluated · "}
                    {when(r.created_at)}
                  </small>
                  <ChevronRight />
                </button>
              ))
            )}
          </section>
        </>
      ) : item && feedback.data !== undefined ? (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            action.run(async () => {
              await api(path, "PUT", {
                rating: data.get("rating"),
                note: data.get("note"),
                acted: data.has("acted"),
                usual_minutes: data.get("usual")
                  ? Number(data.get("usual"))
                  : null,
                nexus_minutes: data.get("nexus")
                  ? Number(data.get("nexus"))
                  : null,
                context: Object.fromEntries(
                  context
                    .map(({ key }) => [key, data.get(key)])
                    .filter(([, impact]) => impact),
                ),
                evidence: Object.fromEntries(
                  item.report.findings
                    .map((f) => [f.line, data.get("evidence-" + f.line)])
                    .filter(([, verdict]) => verdict),
                ),
              });
              finish();
            });
          }}
        >
          <section className="panel box stack">
            <div className="row between wrap">
              <h2>{item.title}</h2>
              <button type="button" onClick={() => go("reviews", id)}>
                Open report <ArrowUpRight />
              </button>
            </div>
            <small>
              {item.report.sample && "Practice only · Excluded from results · "}
              {when(item.created_at)} · {item.report.findings.length} findings
            </small>
          </section>
          <section className="panel box stack">
            <div>
              <h2>Check the evidence</h2>
              <p>
                Does the cited code support the status and explanation? Leave
                unchecked items blank.
              </p>
            </div>
            {item.report.findings.map((f) => (
              <article key={f.line} className="pilotFinding">
                <div className="stack">
                  <div className="row wrap">
                    <span className={"badge " + f.status}>{f.status}</span>
                    <strong>
                      L{f.line} · {f.milestone}
                    </strong>
                  </div>
                  <p>{f.reason}</p>
                  {!!context.length && (
                    <div>
                      {prior.data && (
                        <p>
                          <strong>Earlier without context · </strong>
                          {prior.data.steps[f.line]}
                        </p>
                      )}
                      <p>
                        <strong>Suggested step · </strong>
                        {f.next_step}
                      </p>
                    </div>
                  )}
                  {f.evidence.map((e) => (
                    <div key={e.line}>
                      {e.url ? (
                        <a
                          className="revision"
                          href={e.url}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {e.path} · L{e.source_line}
                        </a>
                      ) : (
                        <small>Snapshot · L{e.line}</small>
                      )}
                      <pre>{e.text}</pre>
                    </div>
                  ))}
                </div>
                {f.evidence.length ? (
                  <label>
                    Evidence for line {f.line}
                    <select
                      name={"evidence-" + f.line}
                      defaultValue={feedback.data?.evidence[f.line] || ""}
                    >
                      <option value="">Unchecked</option>
                      <option value="supported">Supports finding</option>
                      <option value="insufficient">Insufficient</option>
                      <option value="contradicted">Contradicts finding</option>
                    </select>
                  </label>
                ) : (
                  <small>No cited lines to check</small>
                )}
              </article>
            ))}
          </section>
          {!!context.length && (
            <section className="panel box stack">
              <h2>Did project context help?</h2>
              {prior.data ? (
                <p>
                  Compared with the same sources and roadmap lines without
                  selected context. Model responses can vary.{" "}
                  <button
                    className="plain"
                    type="button"
                    onClick={() => go("reviews", prior.data!.id)}
                  >
                    View earlier report
                  </button>
                </p>
              ) : (
                <p>
                  {prior.error ||
                    (prior.data === null
                      ? "No earlier review matched these inputs without context."
                      : "Checking for a comparison…")}
                </p>
              )}
              {context.map(({ key, kind, text, detail }) => (
                <div key={key} className="pilotFinding">
                  <div>
                    <strong>
                      {kind} · {text}
                    </strong>
                    <p>{detail}</p>
                  </div>
                  <label>
                    {kind} impact
                    <select
                      name={key}
                      defaultValue={feedback.data?.context[key] || ""}
                    >
                      <option value="">Unchecked</option>
                      <option value="helpful">Helpful</option>
                      <option value="ignored">Ignored</option>
                      <option value="conflict">Conflicts</option>
                      <option value="irrelevant">Irrelevant</option>
                    </select>
                  </label>
                </div>
              ))}
            </section>
          )}
          <section className="panel box stack">
            <h2>Review feedback</h2>
            <label>
              How useful was this review?
              <select
                required
                name="rating"
                defaultValue={feedback.data?.rating || ""}
              >
                <option value="">Choose a rating</option>
                <option value="helpful">Helpful</option>
                <option value="mixed">Mixed</option>
                <option value="unhelpful">Unhelpful</option>
              </select>
            </label>
            <label className="row">
              <input
                type="checkbox"
                name="acted"
                defaultChecked={feedback.data?.acted}
              />
              I acted on a suggested next step
            </label>
            <p>
              Optional timing · Enter both times in whole minutes, from opening
              the project to choosing a task. Include verification and
              corrections.
            </p>
            <div className="row wrap">
              <label>
                Usual process (min)
                <input
                  name="usual"
                  type="number"
                  min="1"
                  max="1440"
                  defaultValue={feedback.data?.usual_minutes ?? ""}
                />
              </label>
              <label>
                With Nexus (min)
                <input
                  name="nexus"
                  type="number"
                  min="1"
                  max="1440"
                  defaultValue={feedback.data?.nexus_minutes ?? ""}
                />
              </label>
            </div>
            <label>
              Private feedback
              <textarea
                name="note"
                maxLength={1000}
                rows={3}
                defaultValue={feedback.data?.note}
                placeholder="What helped you decide? What did you need to correct?"
              />
            </label>
            {action.error && (
              <p className="error" role="alert">
                {action.error}
              </p>
            )}
            <small>
              Stored with this review. Excluded from model prompts and Markdown
              exports.
            </small>
            <div className="row between wrap">
              <button className="primary" disabled={action.busy}>
                Save evaluation
              </button>
              {feedback.data && (
                <button
                  type="button"
                  className="danger"
                  disabled={action.busy}
                  onClick={() =>
                    confirm(
                      "Remove this evaluation? The report will stay saved.",
                    ) &&
                    action.run(async () => {
                      await api(path, "DELETE");
                      finish();
                    })
                  }
                >
                  <Trash2 /> Delete evaluation
                </button>
              )}
            </div>
          </section>
        </form>
      ) : (
        !issue && <Loading />
      )}
    </div>
  );
}
