import { useState } from "react";
import {
  Archive,
  ArchiveRestore,
  Plus,
  Trash2,
  BookMarked,
} from "lucide-react";
import { api, useAction, useData, type SectionProps } from "./api";
import { Modal, Loading, Empty, when } from "./ui";

export type Checks = {
  conflicts: { kind: string; topic: string; ids: string[] }[];
  active: number;
  retired: string[];
};

export type Decision = {
  id: string;
  statement: string;
  rationale: string;
  archived: boolean;
  created_at: string;
};
export default function Decisions({ root }: SectionProps) {
  const url = root + "decisions",
    rows = useData<Decision[]>(url),
    action = useAction();
  const [open, show] = useState(false);
  const checks = useData<Checks>(url + "/checks", JSON.stringify(rows.data));
  const error = action.error || rows.error || checks.error;
  return (
    <div className="stack">
      <div className="row between wrap">
        <h1>Decisions</h1>
        <button
          className="primary"
          onClick={() => {
            action.clear();
            show(true);
          }}
        >
          <Plus />
          Record decision
        </button>
      </div>
      <p>
        Record a technical choice and why it matters. Select active decisions
        when you run a review. Saved reports keep their own copy.
      </p>
      <small>
        Use a shared topic for exclusive choices, such as [storage] SQLite.
        Opposing instructions like “Enable sync” and “Disable sync” are also
        flagged.
      </small>
      {!!checks.data?.conflicts.length && (
        <section className="panel box stack">
          <h2>Potential conflicts</h2>
          <p>
            Inspect the active decisions. Archive superseded choices below to
            resolve a warning.
          </p>
          {checks.data.conflicts.map((group) => (
            <div key={group.kind + group.topic}>
              <strong>
                {group.kind === "topic"
                  ? "Different choices"
                  : "Opposing instructions"}{" "}
                · {group.topic}
              </strong>
              <ul>
                {rows.data
                  ?.filter((r) => group.ids.includes(r.id))
                  .map((r) => (
                    <li key={r.id}>{r.statement}</li>
                  ))}
              </ul>
            </div>
          ))}
        </section>
      )}
      {!open && error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {rows.data ? (
        rows.data.length ? (
          rows.data.map((d) => (
            <article key={d.id} className="panel box stack">
              <div className="row wrap">
                <span className={"badge " + (d.archived ? "unknown" : "")}>
                  {d.archived ? "Archived" : "Active"}
                </span>
                <small>{when(d.created_at)}</small>
              </div>
              <h2>{d.statement}</h2>
              {d.rationale && <p>{d.rationale}</p>}
              <div className="row wrap">
                <button
                  disabled={action.busy}
                  onClick={() =>
                    action.run(async () => {
                      await api(url + "/" + d.id, "PATCH", {
                        archived: !d.archived,
                      });
                      rows.reload();
                    })
                  }
                >
                  {d.archived ? (
                    <>
                      <ArchiveRestore />
                      Restore
                    </>
                  ) : (
                    <>
                      <Archive />
                      Archive
                    </>
                  )}
                </button>
                <button
                  className="icon"
                  aria-label="Delete decision"
                  disabled={action.busy}
                  onClick={() =>
                    confirm(
                      "Delete decision? Existing reports retain their copies.",
                    ) &&
                    action.run(async () => {
                      await api(url + "/" + d.id, "DELETE");
                      rows.reload();
                    })
                  }
                >
                  <Trash2 />
                </button>
              </div>
            </article>
          ))
        ) : (
          <section className="panel">
            <Empty icon={<BookMarked />} title="No decisions yet">
              <p>Start with a choice that should guide your next review.</p>
            </Empty>
          </section>
        )
      ) : (
        !error && <Loading />
      )}
      {open && (
        <Modal title="Record decision" close={() => show(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const value = Object.fromEntries(new FormData(e.currentTarget));
              action.run(async () => {
                await api(url, "POST", value);
                rows.reload();
                show(false);
              });
            }}
          >
            <label>
              Decision
              <input
                name="statement"
                required
                maxLength={500}
                placeholder="Keep repository access read-only"
              />
            </label>
            <label>
              Reason
              <textarea
                name="rationale"
                maxLength={1000}
                placeholder="Why does this choice matter?"
              />
            </label>
            {error && <p className="error">{error}</p>}
            <button className="primary" disabled={action.busy}>
              Save decision
            </button>
          </form>
        </Modal>
      )}
    </div>
  );
}
