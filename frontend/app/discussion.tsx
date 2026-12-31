import { useState } from "react";
import { MessagesSquare, Send } from "lucide-react";
import { api, useAction, useData } from "./api";

type Turn = { id: number; question: string; answer: string; lines: number[] };
export function Discussion({ url }: { url: string }) {
  const path = url + "/discussion";
  const history = useData<Turn[]>(path);
  const action = useAction();
  const [question, set] = useState("");
  return (
    <section className="panel box stack">
      <h2 className="row">
        <MessagesSquare />
        Ask about this review
      </h2>
      <small>
        Gemini receives this saved report and the last four exchanges. It has no
        live repository access. Answers count toward your hourly limit.
      </small>
      {history.data?.map((turn) => (
        <div className="turn" key={turn.id}>
          <strong>{turn.question}</strong>
          <p>{turn.answer}</p>
          <div className="row wrap">
            {turn.lines.map((line) => (
              <button
                key={line}
                onClick={() =>
                  document.getElementById("finding-" + line)?.scrollIntoView()
                }
              >
                Roadmap L{line}
              </button>
            ))}
          </div>
        </div>
      ))}
      {(history.error || action.error) && (
        <p className="error" role="alert">
          {action.error || history.error}
        </p>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          action.run(async () => {
            await api(path, "POST", { question: question.trim() });
            set("");
            history.reload();
          });
        }}
      >
        <label>
          Follow-up question
          <textarea
            value={question}
            onChange={(e) => set(e.target.value)}
            required
            disabled={action.busy}
            maxLength={1500}
            placeholder="What evidence would confirm this milestone?"
          />
        </label>
        <div className="row between wrap">
          <small>
            {history.data?.length === 50
              ? "Showing the last 50 exchanges"
              : "Saved with this review"}
          </small>
          <button
            className="primary"
            disabled={!question.trim() || action.busy}
          >
            <Send />
            {action.busy ? "Asking…" : "Ask Nexus"}
          </button>
        </div>
      </form>
    </section>
  );
}
