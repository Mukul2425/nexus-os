import { useState } from "react";
import {
  GitBranch,
  GitCommitHorizontal,
  RefreshCw,
  Unplug,
} from "lucide-react";
import { api, useAction, useData, type SectionProps } from "./api";
import Reviews from "./reviews";
import { Loading } from "./ui";

type Link = {
  repository: string;
  default_branch: string;
  authenticated: boolean;
  expires: number;
};
type Branch = { name: string; sha: string };
type Source = { path: string; size: number };
type Pin = { repository: string; branch: string; sha: string };

export default function Repository(props: SectionProps) {
  const url = props.root + "repository";
  const link = useData<Link | null>(url);
  const action = useAction();
  const [repo, setRepo] = useState("");
  return (
    <div className="stack">
      <h1>GitHub repository</h1>
      <p>Choose a branch and pin the code you want Nexus to review.</p>
      {(action.error || link.error) && (
        <p role="alert" className="error">
          {action.error || link.error}
        </p>
      )}
      {link.data === undefined ? (
        !link.error && <Loading />
      ) : link.data ? (
        <>
          <section className="panel box row between wrap">
            <div>
              <div className="row wrap">
                <h2>{link.data.repository}</h2>
                <span className="badge">Read only</span>
              </div>
              <small>
                {link.data.authenticated ? "Token access" : "Public access"} ·
                Connected until{" "}
                {new Date(link.data.expires * 1000).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </small>
            </div>
            <button
              disabled={action.busy}
              onClick={() =>
                action.run(async () => {
                  await api(url, "DELETE");
                  link.reload();
                })
              }
            >
              <Unplug />
              Disconnect
            </button>
          </section>
          <Browser {...props} link={link.data} />
        </>
      ) : (
        <form
          className="panel box"
          onSubmit={(e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const token = String(
              new FormData(form).get("credential") || "",
            ).trim();
            form.reset();
            action.run(async () => {
              await api(url, "PUT", {
                repository: repo.trim(),
                token: token || null,
              });
              link.reload();
            });
          }}
        >
          <h2>Connect a repository</h2>
          <label>
            Owner and repository
            <input
              required
              placeholder="owner/repository"
              value={repo}
              onChange={(e) => setRepo(e.target.value)}
              maxLength={140}
            />
          </label>
          <button
            type="button"
            className="inline"
            onClick={() => setRepo("Mukul2425/nexus-os")}
          >
            Try Mukul2425/nexus-os
          </button>
          <label>
            Fine-grained token (optional)
            <input
              type="password"
              autoComplete="off"
              name="credential"
              placeholder="Leave blank for public access"
            />
          </label>
          <small>
            For private code, grant Contents read access to just this
            repository. Nexus uses the token for up to one hour and stores it
            only in server memory. Disconnect or sign out to remove it.
          </small>
          <button className="primary" disabled={action.busy}>
            <GitBranch />
            {action.busy ? "Connecting…" : "Connect repository"}
          </button>
        </form>
      )}
    </div>
  );
}

function Browser({ root, link, go, draft }: SectionProps & { link: Link }) {
  const url = root + "repository";
  const branches = useData<Branch[]>(url + "/branches");
  const [branch, choose] = useState("");
  const [pin, setPin] = useState<Pin>();
  const [rows, setRows] = useState<Source[]>([]);
  const [paths, select] = useState<string[]>([]);
  const [query, filter] = useState("");
  const action = useAction();
  const current = branches.data?.find((b) => b.name === branch);
  function reset() {
    setPin(undefined);
    setRows([]);
    select([]);
    filter("");
    action.clear();
  }
  const total = rows
    .filter((r) => paths.includes(r.path))
    .reduce((sum, r) => sum + r.size, 0);
  const visible = rows.filter((r) =>
    r.path.toLowerCase().includes(query.trim().toLowerCase()),
  );
  return (
    <>
      <section className="panel box stack">
        <div className="row between wrap">
          <h2>Source revision</h2>
          <button
            disabled={action.busy}
            onClick={() => {
              reset();
              choose("");
              branches.reload();
            }}
          >
            <RefreshCw />
            Refresh branches
          </button>
        </div>
        {(branches.error || action.error) && (
          <p role="alert" className="error">
            {branches.error || action.error}
          </p>
        )}
        <label>
          Branch
          <select
            disabled={action.busy}
            value={branch}
            onChange={(e) => {
              reset();
              choose(e.target.value);
            }}
          >
            <option value="">Choose a branch</option>
            {branches.data?.map((b) => (
              <option key={b.name} value={b.name}>
                {b.name}
                {b.name === link.default_branch ? " (default)" : ""}
              </option>
            ))}
          </select>
        </label>
        {branches.data?.length === 100 && (
          <small>Showing the first 100 branches.</small>
        )}
        {current && (
          <div className="row wrap between">
            <a
              className="revision"
              href={`https://github.com/${link.repository}/commit/${current.sha}`}
              target="_blank"
              rel="noreferrer"
            >
              <GitCommitHorizontal />
              {current.sha.slice(0, 12)}
            </a>
            <button
              className="primary"
              disabled={action.busy}
              onClick={() =>
                action.run(async () => {
                  reset();
                  const chosen = {
                    repository: link.repository,
                    branch,
                    sha: current.sha,
                  };
                  const files = await api<Source[]>(
                    url + "/tree",
                    "POST",
                    chosen,
                  );
                  setRows(files);
                  setPin(chosen);
                })
              }
            >
              {action.busy ? "Loading…" : "Browse files"}
            </button>
          </div>
        )}
      </section>
      {pin && (
        <section className="panel box stack">
          <div className="row wrap between">
            <h2>Implementation files</h2>
            <span className="badge">
              {paths.length}/6 files · {total.toLocaleString("en-US")} / 36,000
              bytes
            </span>
          </div>
          <p>
            Choose small source files and relevant tests. Hidden paths, symbolic
            links and some sensitive filenames are excluded. Check your
            selections for secrets.
          </p>
          <input
            aria-label="Filter files"
            placeholder="Filter by filename or folder"
            value={query}
            onChange={(e) => filter(e.target.value)}
          />
          <fieldset>
            <legend>
              {visible.length} eligible{" "}
              {visible.length === 1 ? "file" : "files"}
            </legend>
            <div>
              {visible.slice(0, 300).map((r) => (
                <label key={r.path}>
                  <input
                    type="checkbox"
                    checked={paths.includes(r.path)}
                    disabled={
                      !paths.includes(r.path) &&
                      (paths.length >= 6 || total + r.size > 36000)
                    }
                    onChange={(e) =>
                      select(
                        e.target.checked
                          ? [...paths, r.path]
                          : paths.filter((p) => p !== r.path),
                      )
                    }
                  />
                  <span>{r.path}</span>
                  <small>{r.size.toLocaleString("en-US")} B</small>
                </label>
              ))}
            </div>
          </fieldset>
          {visible.length > 300 && (
            <small>Showing 300 matches. Filter to narrow the list.</small>
          )}
          {paths.map((p) => (
            <button
              className="row between"
              key={p}
              onClick={() => select(paths.filter((f) => f !== p))}
            >
              <span className="clip">{p}</span>
              <small>Remove</small>
            </button>
          ))}
        </section>
      )}
      {pin && paths.length > 0 && (
        <Reviews
          root={root}
          go={go}
          draft={draft}
          id="new"
          selection={{ ...pin, paths }}
        />
      )}
    </>
  );
}
