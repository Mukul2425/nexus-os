import { useMemo } from "react";
import { recommend, type Source } from "./discovery";

export function Suggestions({
  files,
  milestones,
  selected,
  select,
}: {
  files: Source[];
  milestones: string[];
  selected: string[];
  select: (paths: string[]) => void;
}) {
  const suggestions = useMemo(
    () => recommend(files, milestones, selected),
    [files, milestones, selected],
  );
  return (
    <section className="stack">
      <div className="row between wrap">
        <h2>Suggested files</h2>
        {!!suggestions.length && (
          <button
            type="button"
            onClick={() =>
              select([...selected, ...suggestions.map((s) => s.path)])
            }
          >
            Add suggestions ({suggestions.length})
          </button>
        )}
      </div>
      <small>
        Matched against filenames on this device. Check your selection before
        running the review.
      </small>
      {suggestions.map((s) => (
        <button
          type="button"
          key={s.path}
          className="row between wrap"
          onClick={() => select([...selected, s.path])}
        >
          <span style={{ overflowWrap: "anywhere" }}>+ {s.path}</span>
          <small>
            {s.area} · {s.matches.join(", ")} · {s.size.toLocaleString("en-US")}{" "}
            B
          </small>
        </button>
      ))}
      {!suggestions.length && (
        <p>
          No further matches fit the current selection. You can choose files
          manually above.
        </p>
      )}
      <strong>Selected for review · {selected.length}/6</strong>
      {selected.map((p) => (
        <button
          key={p}
          type="button"
          className="row between"
          onClick={() => select(selected.filter((f) => f !== p))}
        >
          <span className="clip">{p}</span>
          <small>Remove</small>
        </button>
      ))}
    </section>
  );
}
