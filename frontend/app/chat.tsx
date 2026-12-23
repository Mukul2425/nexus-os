import { useData, type Entry, type SectionProps } from "./api";
export default function Chat({ root, id, threads, go }: SectionProps) {
  const history = useData<Entry[]>(
    id ? root + "conversations/" + id + "/messages" : null,
  );
  return (
    <div className="stack">
      <h1>Chat history</h1>
      {threads.map((t) => (
        <button key={t.id} onClick={() => go("chat", t.id)}>
          {t.title}
        </button>
      ))}
      {history.data?.map((m) => (
        <p key={m.id}>{m.content}</p>
      ))}
    </div>
  );
}
