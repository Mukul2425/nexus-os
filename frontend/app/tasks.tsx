import { useState } from "react";
import { Play, ChevronRight, Activity } from "lucide-react";
import { type SectionProps, api, useAction, useData } from "./api";
import { Answer } from "./chat";
import { Loading, when, Empty } from "./ui";

type Run = {
  id: string;
  task: string;
  created_at: string;
  step_count: number;
  tool_call_count: number;
  status: string;
  response: string | null;
};
export default function Tasks({
  root,
  id,
  threads,
  go,
  refresh,
  initial,
}: SectionProps & { initial: string }) {
  const action = useAction();
  const [task, write] = useState(initial);
  const [steps, trace] = useState<{ action: string; success: boolean }[]>([]);
  const [selected, pick] = useState("");
  const runs = useData<Run[]>(
    id ? root + "conversations/" + id + "/runs" : null,
  );
  const current = runs.data?.find((r) => r.id === selected) || runs.data?.[0];
  async function start() {
    const thread =
      id ||
      (await api<{ conversation_id: string }>(root + "conversations", "POST"))
        .conversation_id;
    trace([]);
    const result = await api<{ execution_id: string; steps: typeof steps }>(
      root + "agent/run",
      "POST",
      { message: task, conversation_id: thread },
    );
    write("");
    trace(result.steps);
    pick(result.execution_id);
    refresh();
    if (!id) go("tasks", thread);
    else runs.reload();
  }
  return (
    <div className="stack">
      <h1>Agent tasks</h1>
      <p>
        Delegate a task using project memory, document search, time or
        calculation tools. Each task starts with your instructions.
      </p>
      <form
        className="panel box"
        onSubmit={(e) => {
          e.preventDefault();
          action.run(start);
        }}
      >
        <label>
          Save results in
          <select
            disabled={action.busy}
            value={id}
            onChange={(e) => {
              go("tasks", e.target.value);
              trace([]);
              pick("");
            }}
          >
            <option value="">New conversation</option>
            {threads.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title} · {when(t.updated_at)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Task
          <textarea
            rows={4}
            value={task}
            required
            placeholder="Find our project timeline and calculate the total effort."
            onChange={(e) => write(e.target.value)}
          />
        </label>
        <button className="primary" disabled={action.busy || !task.trim()}>
          <Play />
          {action.busy ? "Running task…" : "Run task"}
        </button>
      </form>
      {(action.error || runs.error) && (
        <div role="alert" className="error">
          {action.error || runs.error}
        </div>
      )}
      {action.busy ? (
        <Loading label="Waiting for the agent" />
      ) : current ? (
        <section className="panel box stack">
          <div className="row wrap">
            <span className="badge">{current.status}</span>
            <small>
              {current.step_count} steps · {current.tool_call_count} tool calls
              · {when(current.created_at)}
            </small>
          </div>
          <h2>{current.task}</h2>
          {!!steps.length && current.id === selected && (
            <div className="row wrap">
              {steps.map((s, i) => (
                <small key={i}>
                  {i + 1}. {s.action}
                  {s.success ? "" : " (failed)"}
                </small>
              ))}
            </div>
          )}
          <Answer
            text={
              current.response ||
              "No answer was produced. Check the task or provider and retry."
            }
          />
        </section>
      ) : (
        <Empty title="No saved runs here" icon={<Activity />}>
          <p>Choose a conversation to see previous results.</p>
        </Empty>
      )}
      {runs.data && runs.data.length > 1 && (
        <div className="panel">
          {runs.data.map((r) => (
            <button
              key={r.id}
              className="listRow"
              onClick={() => {
                trace([]);
                pick(r.id);
              }}
            >
              <span className="clip">{r.task}</span>
              <small>{when(r.created_at)}</small>
              <ChevronRight />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
