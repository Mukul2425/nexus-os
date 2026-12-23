import { useEffect, useState, useRef } from "react";
import Markdown from "react-markdown";
import gfm from "remark-gfm";
import {
  ArrowUp,
  FileText,
  History,
  MessageSquare,
  Plus,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  api,
  request,
  useData,
  useAction,
  type Citation,
  type Entry,
  type SectionProps,
} from "./api";
import { Empty, Loading, Modal, when } from "./ui";

export function Answer({ text }: { text: string }) {
  return (
    <div className="markdown">
      <Markdown
        remarkPlugins={[gfm]}
        components={{
          img: () => null,
          a: ({ href, children }) =>
            href?.startsWith("https://") ? (
              <a href={href} target="_blank" rel="noreferrer">
                {children}
              </a>
            ) : (
              <span>{children}</span>
            ),
        }}
      >
        {text}
      </Markdown>
    </div>
  );
}
export default function Chat({ root, id, threads, go, refresh }: SectionProps) {
  const cid = id === "history" ? "" : id;
  const [history, show] = useState(id === "history"),
    [question, ask] = useState(""),
    [pending, set] = useState(""),
    [text, write] = useState("");
  const [source, view] = useState<Citation>();
  const passage = useData<{ content: string }>(
    source
      ? root +
          `documents/${source.document_id}/versions/${source.version}/chunks/${source.chunk_id}`
      : null,
  );
  const messages = useData<Entry[]>(
    cid ? root + "conversations/" + cid + "/messages" : null,
  );
  const action = useAction(),
    bottom = useRef<HTMLDivElement>(null),
    abort = useRef<AbortController | null>(null);
  useEffect(() => () => abort.current?.abort(), []);
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [messages.data, text, pending]);
  async function send() {
    const message = question.trim();
    if (!message) return;
    const c = new AbortController();
    abort.current = c;
    set(message);
    ask("");
    write("");
    try {
      const thread =
        cid ||
        (
          await api<{ conversation_id: string }>(
            root + "conversations",
            "POST",
            undefined,
            c.signal,
          )
        ).conversation_id;
      const r = await request(
        root + "chat/stream",
        "POST",
        { conversation_id: thread, message },
        c.signal,
      );
      const reader = r.body!.pipeThrough(new TextDecoderStream()).getReader();
      let answer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        answer += value;
        write(answer);
      }
      if (c.signal.aborted) return;
      if (!answer) throw new Error("No answer received. Please retry.");
      refresh();
      if (!cid) go("chat", thread);
      else messages.reload();
    } catch (e) {
      ask(message);
      refresh();
      throw e;
    } finally {
      set("");
      write("");
    }
  }
  return (
    <div className="chatFlow">
      <header className="row">
        <h2 className="clip">
          {threads.find((t) => t.id === cid)?.title || "New chat"}
        </h2>
        <button
          className="icon"
          aria-label="Chat history"
          onClick={() => show(true)}
        >
          <History />
        </button>
        {cid && (
          <>
            <button
              className="icon"
              disabled={action.busy}
              aria-label="Delete chat"
              onClick={() =>
                confirm("Delete conversation and saved tasks?") &&
                action.run(async () => {
                  await api(root + "conversations/" + cid, "DELETE");
                  refresh();
                  go("chat");
                })
              }
            >
              <Trash2 />
            </button>
            <button
              className="icon"
              aria-label="New chat"
              onClick={() => go("chat")}
            >
              <Plus />
            </button>
          </>
        )}
      </header>
      <div className="messages">
        {cid && !messages.data && !messages.error && <Loading />}
        {!pending && (!cid || messages.data?.length === 0) && (
          <Empty icon={<Sparkles />} title="What would you like to know?">
            <p>Ask about your project’s documents and saved decisions.</p>
            <div className="row wrap suggestions">
              {["Summarize my roadmap", "What have we decided?"].map((q) => (
                <button key={q} onClick={() => ask(q)}>
                  {q}
                </button>
              ))}
            </div>
          </Empty>
        )}
        {messages.data?.map((m) =>
          m.role === "user" ? (
            <div className="bubble" key={m.id}>
              {m.content}
            </div>
          ) : (
            <article key={m.id}>
              <strong className="row">
                <Sparkles />
                Nexus
              </strong>
              <Answer text={m.content} />
              {!!m.sources?.length && (
                <div className="row wrap sources">
                  <small>Retrieved sources</small>
                  {m.sources.map((s) => (
                    <button
                      key={s.document_id + s.chunk_id}
                      onClick={() => view(s)}
                    >
                      <FileText />
                      {s.document} · v{s.version} · chunk {s.chunk_id + 1}
                    </button>
                  ))}
                </div>
              )}
            </article>
          ),
        )}
        {pending && (
          <>
            <div className="bubble">{pending}</div>
            <article aria-live="polite">
              {text ? (
                <Answer text={text} />
              ) : (
                <Loading label="Searching your project" />
              )}
            </article>
          </>
        )}
        <div ref={bottom} />
      </div>
      {(action.error || messages.error) && (
        <p className="error" role="alert">
          {action.error || messages.error}
        </p>
      )}
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          action.run(send);
        }}
      >
        <textarea
          value={question}
          aria-label="Message Nexus"
          onChange={(e) => ask(e.target.value)}
          placeholder="Message Nexus…"
          rows={2}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              if (!action.busy) e.currentTarget.form?.requestSubmit();
            }
          }}
        />
        <button
          aria-label="Send message"
          className="primary"
          disabled={!question.trim() || action.busy || !!messages.error}
        >
          <ArrowUp />
        </button>
      </form>
      {history && (
        <Modal title="Chat history" close={() => show(false)}>
          {!threads.length && <p>No conversations yet.</p>}
          {threads.map((t) => (
            <button
              key={t.id}
              className="listRow"
              onClick={() => {
                show(false);
                go("chat", t.id);
              }}
            >
              <MessageSquare />
              <span className="clip">{t.title}</span>
              <small>{when(t.updated_at)}</small>
            </button>
          ))}
        </Modal>
      )}
      {source && (
        <Modal
          title={source.document + " · v" + source.version}
          close={() => view(undefined)}
        >
          {passage.error ? (
            <p>{passage.error}</p>
          ) : passage.data ? (
            <pre>{passage.data.content}</pre>
          ) : (
            <Loading />
          )}
        </Modal>
      )}
    </div>
  );
}
