import { useMemo } from "react";
import { inventory, type Source } from "./discovery";

export default function DiscoveryPanel({
  files,
  area,
  focus,
  filter,
}: {
  files: Source[];
  area: string;
  focus: (name: string) => void;
  filter: (value: string) => void;
}) {
  const map = useMemo(() => inventory(files), [files]);
  if (!files.length) return <p>No eligible files in this revision.</p>;
  return (
    <section className="panel box stack discovery">
      <div className="row between wrap">
        <div>
          <div className="eyebrow">Eligible paths only</div>
          <h2>Repository map</h2>
        </div>
        <small>
          {files.length} files · {map.folders.length} top-level groups
        </small>
      </div>
      <div>
        <div className="distribution" aria-hidden="true">
          {map.languages.map(([language, count], i) => (
            <span
              key={language}
              style={{ flex: count, background: colors[i % colors.length] }}
            />
          ))}
        </div>
        <div className="row wrap">
          {map.languages.map(([language, count], i) => (
            <small key={language}>
              <span style={{ color: colors[i % colors.length] }}>●</span>{" "}
              {language} {count}
            </small>
          ))}
        </div>
      </div>
      <div className="row wrap">
        {map.areas.map(([name, count]) => (
          <button
            key={name}
            aria-pressed={name === area}
            className={name === area ? "primary" : ""}
            onClick={() => focus(name === area ? "" : name)}
          >
            {name} · {count}
          </button>
        ))}
      </div>
      <div className="row wrap">
        <strong>Top folders</strong>
        {map.folders.slice(0, 5).map(([folder, count]) =>
          folder === "(root)" ? (
            <small key={folder}>Root · {count}</small>
          ) : (
            <button
              key={folder}
              className="plain"
              onClick={() => {
                focus("");
                filter(folder);
              }}
            >
              {folder} · {count}
            </button>
          ),
        )}
      </div>
      {!!map.entries.length && (
        <div className="row wrap">
          <strong>Possible entry points</strong>
          {map.entries.map(({ path }) => (
            <button
              key={path}
              className="plain"
              onClick={() => {
                focus("");
                filter(path);
              }}
            >
              {path}
            </button>
          ))}
        </div>
      )}
      <small>
        Areas and entry points are inferred from filenames. Choose an area to
        filter the list below. No source contents have been fetched by this map.
      </small>
    </section>
  );
}
const colors = [
  "#24675b",
  "#dc773a",
  "#7088a7",
  "#855f87",
  "#bba34c",
  "#738a69",
];
