import { useState, type FormEvent } from "react";
import {
  FileText,
  Upload,
  Plus,
  Brain,
  Trash2,
  ChevronRight,
  Pencil,
} from "lucide-react";
import { type SectionProps, useData, useAction, api } from "./api";
import { Modal, Empty, Loading, when } from "./ui";

export type Doc = {
  id: string;
  name: string;
  version: number;
  created_at: string;
};
export type Revision = {
  id: string;
  version: number;
  chunks: number;
  content: string;
  created_at: string;
};
export type Memory = {
  id: string;
  content: string;
  importance: number;
  memory_type: string;
  updated_at: string;
};
export type Memories = { memories: Memory[]; total: number };
export function Library({ root }: SectionProps) {
  const url = root + "documents";
  const docs = useData<Doc[]>(url);
  const [modal, show] = useState<"upload" | "view" | "replace">();
  const [doc, pick] = useState<Doc>();
  const [number, choose] = useState(1);
  const path = doc ? url + "/" + doc.id : null;
  const versions = useData<Revision[]>(path ? path + "/versions" : null);
  const source = useData<Revision>(path ? path + "?version=" + number : null);
  const action = useAction();
  function close() {
    show(undefined);
    pick(undefined);
    action.clear();
  }
  function upload(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    action.run(async () => {
      const replace = modal === "replace";
      await api(
        replace ? path + "?expected_version=" + doc?.version : url,
        replace ? "PUT" : "POST",
        data,
      );
      docs.reload();
      close();
    });
  }
  return (
    <div className="stack">
      <header className="row between wrap">
        <h1>Documents</h1>
        <button className="primary" onClick={() => show("upload")}>
          <Upload />
          Upload document
        </button>
      </header>
      <p>Chat uses the current version of each document in this project.</p>
      <div className="panel">
        {docs.error ? (
          <div className="error">{docs.error}</div>
        ) : !docs.data ? (
          <Loading />
        ) : docs.data.length ? (
          docs.data.map((d) => (
            <button
              className="listRow"
              key={d.id}
              onClick={() => {
                pick(d);
                choose(d.version);
                show("view");
              }}
            >
              <span className="tile">
                <FileText />
              </span>
              <span className="clip">{d.name}</span>
              <small>v{d.version}</small>
              <ChevronRight />
            </button>
          ))
        ) : (
          <Empty icon={<FileText />} title="No documents yet">
            <p>
              Upload a roadmap or notes as Markdown or plain text to give Nexus
              project context.
            </p>
          </Empty>
        )}
      </div>
      {modal && (
        <Modal
          title={modal === "upload" ? "Upload document" : doc!.name}
          close={close}
        >
          {action.error && (
            <p className="error" role="alert">
              {action.error}
            </p>
          )}
          {modal === "view" ? (
            <div className="stack">
              <label>
                Version
                <select
                  value={number}
                  onChange={(e) => choose(Number(e.target.value))}
                >
                  {versions.data?.map((v) => (
                    <option key={v.id} value={v.version}>
                      v{v.version} · {when(v.created_at)}
                    </option>
                  ))}
                </select>
              </label>
              {source.error || versions.error ? (
                <p className="error">{source.error || versions.error}</p>
              ) : source.data ? (
                <pre>{source.data.content}</pre>
              ) : (
                <Loading />
              )}
              <div className="row between wrap">
                <button
                  className="danger"
                  disabled={action.busy}
                  onClick={() =>
                    confirm(
                      "Delete this document and all its versions? Saved answers and reviews are retained.",
                    ) &&
                    action.run(async () => {
                      await api(path!, "DELETE");
                      docs.reload();
                      close();
                    })
                  }
                >
                  <Trash2 />
                  Delete document
                </button>
                <button onClick={() => show("replace")}>
                  <Upload />
                  Upload new version
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={upload}>
              <label>
                {modal === "replace"
                  ? "Choose the revised file with the same name"
                  : "Choose a .txt or .md file"}
                <input type="file" accept=".txt,.md" name="document" required />
              </label>
              <small>
                UTF-8 · Up to 1 MiB and 128 chunks by default. Indexing sends
                the text to the embedding provider.
              </small>
              <button className="primary" disabled={action.busy}>
                {action.busy
                  ? "Indexing…"
                  : modal === "replace"
                    ? "Save version"
                    : "Upload"}
              </button>
            </form>
          )}
        </Modal>
      )}
    </div>
  );
}
export function MemoriesPanel({ root }: SectionProps) {
  const url = root + "memories";
  const [offset, page] = useState(0);
  const items = useData<Memories>(url + "?limit=30&offset=" + offset);
  const [editing, edit] = useState<Memory | null>();
  const action = useAction();
  function close() {
    edit(undefined);
    action.clear();
  }
  function done() {
    items.reload();
    page(0);
    close();
  }
  function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    action.run(async () => {
      await api(
        editing ? url + "/" + editing.id : url,
        editing ? "PATCH" : "POST",
        { ...data, importance: Number(data.importance) },
      );
      done();
    });
  }
  return (
    <div className="stack">
      <header className="row between wrap">
        <h1>Memory</h1>
        <button className="primary" onClick={() => edit(null)}>
          <Plus />
          Add memory
        </button>
      </header>
      <p>
        Saved decisions and preferences can inform future answers within this
        project. Nexus may save details from chat automatically.
      </p>
      {items.error ? (
        <p className="error">{items.error}</p>
      ) : !items.data ? (
        <Loading />
      ) : items.data.memories.length ? (
        <div className="memoryGrid">
          {items.data.memories.map((m) => (
            <button key={m.id} className="panel note" onClick={() => edit(m)}>
              <div className="row between">
                <span className="badge">
                  {m.memory_type === "semantic" ? "Fact" : "Event"} ·{" "}
                  {m.importance}/5
                </span>
                <Pencil />
              </div>
              <span>{m.content}</span>
              <small>{when(m.updated_at)}</small>
            </button>
          ))}
        </div>
      ) : (
        <Empty icon={<Brain />} title="No memories yet">
          <p>Add a decision you want Nexus to remember.</p>
        </Empty>
      )}
      {items.data && items.data.total > 30 && (
        <div className="row">
          <button disabled={!offset} onClick={() => page(offset - 30)}>
            Previous
          </button>
          <button
            disabled={items.data.total <= offset + 30}
            onClick={() => page(offset + 30)}
          >
            Next
          </button>
        </div>
      )}
      {editing !== undefined && (
        <Modal title={editing ? "Edit memory" : "Add memory"} close={close}>
          <form onSubmit={save}>
            <label>
              Memory text
              <textarea
                name="content"
                rows={5}
                defaultValue={editing?.content}
                required
                maxLength={2000}
                placeholder="We chose SQLite for the pilot."
              />
            </label>
            <label>
              Type
              <select name="memory_type" defaultValue={editing?.memory_type}>
                <option value="semantic">Fact or preference</option>
                <option value="episodic">Past event</option>
              </select>
            </label>
            <label>
              Importance
              <select name="importance" defaultValue={editing?.importance || 3}>
                {[1, 2, 3, 4, 5].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
            {action.error && <p className="error">{action.error}</p>}
            <div className="row between">
              {editing && (
                <button
                  className="danger"
                  disabled={action.busy}
                  type="button"
                  onClick={() =>
                    confirm("Remove this memory from future retrieval?") &&
                    action.run(async () => {
                      await api(url + "/" + editing.id, "DELETE");
                      done();
                    })
                  }
                >
                  <Trash2 />
                  Delete memory
                </button>
              )}
              <button disabled={action.busy} className="primary">
                Save memory
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
