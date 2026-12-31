import { useState } from "react";
import {
  GitBranch,
  GitCommitHorizontal,
  RefreshCw,
  Unplug,
} from "lucide-react";
import { api, useAction, useData, type SectionProps } from "./api";
import { Guided } from "./guided";
import Reviews, { type Report } from "./reviews";
import { Loading } from "./ui";

type Link = {
  repository: string;
  default_branch: string;
  authenticated: boolean;
  expires: number;
};
type Branch = { name: string; sha: string };
import { role, type Source } from "./discovery";
import DiscoveryPanel from "./discovery-panel";

function SelectionChanges({
  prior,
  pin,
  rows,
}: {
  prior: Report["report"]["snapshot"];
  pin: Pin;
  rows: Source[];
}) {
  const files =
    prior.paths?.map((path) => {
      const file = rows.find((r) => r.path === path);
      const previous = prior.blob_ids?.[path];
      const state = !file
        ? "Unavailable"
        : !previous
          ? prior.sha === pin.sha
            ? "Unchanged"
            : "No baseline"
          : previous === file.blob_id
            ? "Unchanged"
            : "Changed";
      return { path, state };
    }) || [];
  if (!files.length) return null;
  return (
    <div className="stack">
      <div className="row between wrap">
        <strong>Previously reviewed files</strong>
        {prior.sha !== pin.sha && (
          <a
            className="revision"
            href={`https://github.com/${pin.repository}/compare/${prior.sha}..${pin.sha}`}
            target="_blank"
            rel="noreferrer"
          >
            Compare commits on GitHub
          </a>
        )}
      </div>
      {files.map(({ path, state }) => (
        <div key={path} className="row wrap">
          <span
            className={"badge " + (state === "Changed" ? "partial" : "unknown")}
          >
            {state}
          </span>
          <span style={{ overflowWrap: "anywhere" }}>{path}</span>
        </div>
      ))}
      <small>
        Compared by file contents. Unavailable files may have moved or fallen
        outside the selection rules. Older reports may lack file identifiers.
      </small>
    </div>
  );
}
type Pin = { repository: string; branch: string; sha: string };

export default function Repository(props: SectionProps) {
  const url = props.root + "repository";
  const link = useData<Link | null>(url);
  const previous = useData<Report>(
    props.id ? props.root + "reviews/" + props.id : null,
  );
  const prior = previous.data?.report;
  const revisit = prior?.snapshot.sha ? prior : undefined;
  const action = useAction();
  const [repo, setRepo] = useState("");
  return (
    <div className="stack">
      <h1>GitHub repository</h1>
      {previous.error && (
        <p role="alert" className="error">
          {previous.error}
        </p>
      )}
      {revisit && (
        <p className="panel box">
          Earlier review ·{" "}
          <strong>
            {revisit.snapshot.name} · {revisit.snapshot.branch} ·{" "}
            {revisit.snapshot.sha?.slice(0, 10)}
          </strong>
          <br />
          {link.data?.repository !== revisit.snapshot.name
            ? "Connect the earlier repository to repeat this review."
            : "Browse files to check the latest revision. Confirm your files, roadmap, decisions and memories before running."}
        </p>
      )}
      <p>
        {props.preview
          ? "Browse public source, enter up to eight goals and inspect the matching code. Each account gets ten operations per hour. Index and preview uses two. Check usage in Project settings."
          : "Choose a branch and pin the code you want Nexus to review."}
      </p>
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
          <Browser
            key={previous.data?.id}
            {...props}
            link={link.data}
            prior={
              revisit?.snapshot.name === link.data.repository
                ? revisit
                : undefined
            }
          />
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
          {revisit && (
            <button
              type="button"
              onClick={() => setRepo(revisit.snapshot.name)}
            >
              Use {revisit.snapshot.name}
            </button>
          )}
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
          {!props.preview && (
            <>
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
                repository. Nexus uses the token for up to one hour and stores
                it only in server memory. Disconnect or sign out to remove it.
              </small>
            </>
          )}
          <button className="primary" disabled={action.busy}>
            <GitBranch />
            {action.busy ? "Connecting…" : "Connect repository"}
          </button>
        </form>
      )}
    </div>
  );
}

function Browser({
  preview,
  root,
  link,
  go,
  draft,
  prior,
}: SectionProps & { link: Link; prior?: Report["report"] }) {
  const url = root + "repository";
  const branches = useData<Branch[]>(url + "/branches");
  const [notes, edit] = useState("");
  const goals = notes
    .split("\n")
    .map((s) => s.trim())
    .filter(Boolean);
  const [branch, choose] = useState(prior?.snapshot.branch || "");
  const [notice, notify] = useState("");
  const [pin, setPin] = useState<Pin>();
  const [rows, setRows] = useState<Source[]>([]);
  const [paths, select] = useState<string[]>([]);
  const [area, focus] = useState("");
  const [query, filter] = useState("");
  const action = useAction();
  const current = branches.data?.find((b) => b.name === branch);
  function reset() {
    notify("");
    setPin(undefined);
    setRows([]);
    select([]);
    focus("");
    filter("");
    action.clear();
  }
  const total = rows
    .filter((r) => paths.includes(r.path))
    .reduce((sum, r) => sum + r.size, 0);
  const visible = rows.filter(
    (r) =>
      (!area || role(r.path) === area) &&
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
                  const previousPaths = prior?.snapshot.paths;
                  if (previousPaths && prior.snapshot.branch === branch) {
                    const found = files.filter((row) =>
                      previousPaths.includes(row.path),
                    );
                    if (
                      found.length === previousPaths.length &&
                      found.length <= 6 &&
                      found.reduce((n, r) => n + r.size, 0) <= 36000
                    ) {
                      select(previousPaths);
                      notify(
                        "Previous files selected. Check their current contents before sharing.",
                      );
                    } else
                      notify(
                        "Earlier files changed size or availability. Please select the files to review.",
                      );
                  }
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
      {pin && !preview && (
        <DiscoveryPanel
          files={rows}
          area={area}
          focus={focus}
          filter={filter}
        />
      )}
      {pin && preview && (
        <section className="panel box stack">
          <label>
            What should the code do?
            <textarea
              rows={4}
              placeholder="Register a new account"
              value={notes}
              onChange={(e) => edit(e.target.value)}
              maxLength={2568}
            />
          </label>
          <small>
            One goal per line · up to eight goals of 320 characters each.
            Changing goals resets the file selection. This preview is temporary.
          </small>
          {goals.length > 8 || goals.some((g) => g.length > 320) ? (
            <p role="alert">Shorten your goals to continue.</p>
          ) : (
            goals.length > 0 && (
              <Guided
                key={JSON.stringify([pin, goals])}
                root={root}
                go={go}
                selection={{ ...pin, paths: [] }}
                goals={goals}
                files={rows}
              />
            )
          )}
        </section>
      )}
      {pin && !preview && (
        <section className="panel box stack">
          <div className="row wrap between">
            <h2>Implementation files</h2>
            <span className="badge">
              {paths.length}/6 files · {total.toLocaleString("en-US")} / 36,000
              bytes
            </span>
          </div>
          <p>
            Select up to six full files, or skip this step and choose Guided
            review below to search up to 16 files. Hidden paths, symbolic links
            and some sensitive filenames are excluded. Check your selections for
            secrets.
          </p>
          {prior && prior.snapshot.branch === pin.branch && (
            <SelectionChanges prior={prior.snapshot} pin={pin} rows={rows} />
          )}
          {notice && <strong>{notice}</strong>}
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
        </section>
      )}
      {pin && !preview && (
        <Reviews
          root={root}
          go={go}
          draft={draft}
          id="new"
          prior={prior?.snapshot.branch === branch ? prior : undefined}
          selection={{ ...pin, paths }}
          discovery={{ files: rows, select }}
        />
      )}
    </>
  );
}
