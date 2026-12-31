import { useState } from "react";
import { RefreshCw } from "lucide-react";
import { api, useAction } from "./api";
import type { Report } from "./reviews";

type Delta = {
  pin: {repository: string; branch: string; sha: string};
  base: string;
  files: { path: string; status: string }[];
  affected: { line: number; reason: string }[];
  fits: boolean;
};

export default function Changes({root, item}: {root: string; item: Report}) {
  const [delta, set] = useState<Delta>();
  const action = useAction();
  const url = root + "repository/";
  return (
    <section className="panel box stack planView">
      <div className="row between wrap">
        <h2>Since this review</h2>
        <button disabled={action.busy} onClick={() => action.run(async () => {
          set(undefined);
          set(await api<Delta>(url+"changes", "POST", {review_id:item.id}));
        })}><RefreshCw />{action.busy ? "Checking…" : "Check for changes"}</button>
      </div>
      <small>Checks the connected GitHub branch on demand. Only previously selected files are compared. No Gemini call.</small>
      {action.error && <p className="error" role="alert">{action.error}</p>}
      {delta && <>
        <strong>{delta.base === delta.pin.sha ? "Branch is still at the reviewed commit" : "Checked revision · " + delta.pin.sha.slice(0,12)}</strong>
        {delta.files.map(f => <div className="row wrap" key={f.path}>
          <span className="badge">{f.status}</span><span>{f.path}</span>
        </div>)}
        {delta.affected.length ? <div><h3>Potentially affected milestones</h3>
          {delta.affected.map(a => <p key={a.line}>L{a.line} · {a.reason} · {item.report.findings.find(f=>f.line===a.line)?.milestone}</p>)}
        </div> : <p>No direct impact found in the saved citations or dependencies.</p>}
        {!delta.fits && delta.base !== delta.pin.sha && <p>Earlier files are unavailable or exceed the review limit. Use Review branch again to select a new scope.</p>}
      </>}
    </section>
  );
}
