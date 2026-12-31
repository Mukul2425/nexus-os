"use client";
import { useState, useEffect } from "react";
import {
  LayoutGrid,
  MessagesSquare,
  Plus,
  LogOut,
  Menu,
  FolderClosed,
  Pencil,
  Trash2,
  ChevronsUpDown,
  X,
  ArrowUpRight,
  ChevronRight,
  MessageSquare,
  PanelsTopLeft,
} from "lucide-react";
import { Brand, Modal, Loading, Empty, when } from "./ui";
import {
  api,
  useData,
  useAction,
  type Project,
  type Thread,
  type User,
  type SectionProps,
} from "./api";
import ProgressPanel from "./progress";
import Landscape from "./landscape";
import { Library, MemoriesPanel } from "./library";
import { Files, Brain } from "lucide-react";
import Tasks from "./tasks";
import Decisions from "./decisions";
import Repository from "./repository";
import { GitBranch, BookMarked } from "lucide-react";
import Reviews from "./reviews";
import ImplementationPlan from "./implementation-plan";
import { BookOpenCheck, Workflow } from "lucide-react";
import Chat from "./chat";
import Pilot from "./pilot";
import { ClipboardCheck } from "lucide-react";

const allSections = [
  { key: "overview", label: "Overview", Icon: LayoutGrid },
  { key: "chat", label: "Chat", Icon: MessagesSquare },
  { key: "documents", label: "Documents", Icon: Files },
  { key: "memory", label: "Memory", Icon: Brain },
  { key: "tasks", label: "Tasks", Icon: Workflow },
  { key: "decisions", label: "Decisions", Icon: BookMarked },
  { key: "repository", label: "GitHub", Icon: GitBranch },
  { key: "pilot", label: "Pilot", Icon: ClipboardCheck },
  { key: "reviews", label: "Reviews", Icon: BookOpenCheck },
];
export default function Workspace({
  user,
  end,
  preview,
}: {
  user: User;
  preview: boolean;
  end: () => void;
}) {
  const sections = preview
    ? allSections.filter((s) =>
        ["overview", "repository", "decisions", "pilot", "reviews"].includes(
          s.key,
        ),
      )
    : allSections;
  const projects = useData<Project[]>("projects");
  const [draft, setDraft] = useState<{ root: string; text: string }>();
  const [historyVersion, setHistoryVersion] = useState(0);
  const [hash, route] = useState(location.hash);
  const [open, drawer] = useState(false),
    [modal, setModal] = useState("");
  const action = useAction();
  useEffect(() => {
    const update = () => {
      route(location.hash);
      if (location.hash.split("/")[1] !== "tasks") setDraft(undefined);
      drawer(false);
      setModal("");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  const [projectId, tab, id] = hash.slice(1).split("/");
  const project =
    projects.data?.find((p) => p.id === projectId) || projects.data?.[0];
  const usage = useData<{ used: number; limit: number; resets_at: number }>(
    modal === "Project settings" ? "auth/usage" : null,
  );
  const current =
    sections.find((s) => s.key === tab && project?.id === projectId) ||
    sections[0];
  const root = "projects/" + project?.id + "/";
  const threads = useData<Thread[]>(
    project ? root + "conversations?limit=100" : null,
  );
  const go = (key: string, item = "") => {
    drawer(false);
    if (preview && key === "reviews" && item === "new") {
      key = "repository";
      item = "";
    }
    location.hash = [project?.id, key, item].join("/");
  };
  const navigate = (key: string) => go(key);
  const show = (name: string) => {
    action.clear();
    setModal(name);
  };
  const select = (pid: string) => {
    location.hash = pid + "/overview";
    show("");
    drawer(false);
  };
  const demoButton = (
    <button
      disabled={action.busy}
      onClick={() =>
        action.run(async () => {
          const demo = await api<Project>("projects/demo", "POST");
          projects.reload();
          select(demo.id);
        })
      }
    >
      <BookOpenCheck /> Explore demo
    </button>
  );
  const props: SectionProps = {
    preview,
    draft: (item) => {
      if (preview) {
        show("Task draft");
      }
      setDraft({
        root,
        text: [
          item.milestone,
          item.next_step,
          "Acceptance test · " + item.acceptance,
          item.note,
        ]
          .filter(Boolean)
          .join("\n\n"),
      });
      if (!preview) go("tasks");
    },
    root,
    id: /^[a-zA-Z0-9_-]+$/.test(id || "") ? id : "",
    go,
    refresh: threads.reload,
    threads: threads.data || [],
  };
  const screenError =
    projects.error || threads.error || (!modal && action.error);
  const recent = props.threads.slice(0, 5);
  return (
    <div className="shell">
      {open && (
        <button
          className="scrim"
          aria-label="Dismiss navigation"
          onClick={() => drawer(false)}
        />
      )}
      <aside className={"sidebar " + (open ? "opened" : "")}>
        <div className="row between">
          <Brand />
          <button
            className="icon mobile"
            aria-label="Close navigation"
            onClick={() => drawer(false)}
          >
            <X />
          </button>
        </div>
        <button
          className="selector"
          aria-label="Switch project"
          onClick={() => show("Projects")}
        >
          <span className="tile">
            <FolderClosed />
          </span>
          <span className="clip">{project?.name || "Select a project"}</span>
          <ChevronsUpDown />
        </button>
        {project && (
          <>
            <div className="eyebrow">Workspace</div>
            <nav>
              {sections.map(({ key, Icon, label }) => (
                <button
                  key={key}
                  onClick={() => navigate(key)}
                  aria-current={current.key === key ? "page" : undefined}
                >
                  <Icon />
                  {label}
                </button>
              ))}
            </nav>
            {!preview && (
              <>
                <div className="row between recentLabel">
                  <div className="eyebrow">Recent chats</div>
                  <button
                    className="icon"
                    aria-label="Start chat"
                    onClick={() => go("chat")}
                  >
                    <Plus />
                  </button>
                </div>
                {recent.map((t) => (
                  <button
                    className="recent"
                    key={t.id}
                    onClick={() => go("chat", t.id)}
                  >
                    <MessageSquare />
                    <span className="clip">{t.title}</span>
                  </button>
                ))}
                {!recent.length && (
                  <small className="inset">No conversations yet</small>
                )}
              </>
            )}
          </>
        )}
        <div className="identity row">
          <span className="avatar">{user.username[0].toUpperCase()}</span>
          <strong className="clip">{user.username}</strong>
          <button
            aria-label="Sign out"
            title="Sign out"
            className="icon"
            onClick={() =>
              action.run(async () => {
                await api("auth/logout", "POST");
                location.hash = "";
                end();
              })
            }
          >
            <LogOut />
          </button>
        </div>
      </aside>
      <div className="desk">
        <header className="top row">
          <button
            className="mobile icon"
            aria-label="Open navigation"
            onClick={() => drawer(true)}
          >
            <Menu />
          </button>
          <PanelsTopLeft />
          <span className="clip">{project?.name || "Workspace"}</span>
          {project && (
            <>
              <ChevronRight />
              <strong>{current.label}</strong>
              <button
                className="icon"
                title="Project settings"
                aria-label="Project settings"
                onClick={() => show("Project settings")}
              >
                <Pencil />
              </button>
            </>
          )}
        </header>
        <main
          className={"content " + current.key}
          key={project?.id + current.key + historyVersion}
        >
          {preview && (
            <p className="eyebrow">
              Private beta · Public code only · AI disabled
            </p>
          )}
          {screenError && (
            <div role="alert" className="error">
              {screenError}{" "}
              <button
                onClick={() => {
                  projects.reload();
                  threads.reload();
                  action.clear();
                }}
              >
                Retry
              </button>
            </div>
          )}
          {!projects.data ? (
            !projects.error && <Loading />
          ) : !project ? (
            <div className="start panel">
              <div className="panorama">
                <Landscape />
              </div>
              <Empty icon={<FolderClosed />} title="Create your first project">
                <p>
                  {preview
                    ? "Explore a public repository or try the sample reviews. Use a unique password and keep private data out of this beta."
                    : "Keep conversations, documents and decisions together in a private workspace."}
                </p>
                <div className="row wrap">
                  <button
                    className="primary"
                    onClick={() => show("New project")}
                  >
                    <Plus />
                    New project
                  </button>
                  {demoButton}
                </div>
              </Empty>
            </div>
          ) : current.key === "tasks" ? (
            <Tasks
              {...props}
              initial={draft?.root === root ? draft.text : ""}
            />
          ) : current.key === "decisions" ? (
            <Decisions {...props} />
          ) : current.key === "repository" ? (
            <Repository {...props} key={id} />
          ) : current.key === "pilot" ? (
            <Pilot {...props} key={id} />
          ) : current.key === "reviews" && props.id.startsWith("plan-") ? (
            <ImplementationPlan {...props} id={props.id.slice(5)} />
          ) : current.key === "reviews" ? (
            <Reviews
              {...props}
              id={preview && id === "new" ? "" : props.id}
              key={id}
            />
          ) : current.key === "documents" ? (
            <Library {...props} />
          ) : current.key === "memory" ? (
            <MemoriesPanel {...props} />
          ) : current.key === "chat" ? (
            <Chat {...props} key={id} />
          ) : (
            <div className="stack home">
              <div className="row between wrap">
                <h1>{project.name}</h1>
                {preview ? (
                  <button onClick={() => go("repository")}>
                    Explore code <ArrowUpRight />
                  </button>
                ) : (
                  <button className="primary" onClick={() => go("chat")}>
                    <Plus />
                    New chat
                  </button>
                )}
              </div>
              {project.demo && (
                <div className="panel box">
                  <div className="eyebrow">Guided demo · Sample data</div>
                  <p>
                    Open the latest review, compare the two versions and draft a
                    task for a missing feature. These steps use no AI quota.
                  </p>
                </div>
              )}
              <ProgressPanel {...props} />
              <div className="grid-actions">
                {sections.slice(1, 5).map(({ key, Icon, label }) => (
                  <button key={key} onClick={() => go(key)}>
                    <span className="tile">
                      <Icon />
                    </span>
                    {label}
                    <ArrowUpRight />
                  </button>
                ))}
              </div>
              {!preview && (
                <section className="panel">
                  <header className="row between">
                    <h2>Recent conversations</h2>
                    <button
                      className="plain"
                      onClick={() => go("chat", "history")}
                    >
                      View all <ChevronRight />
                    </button>
                  </header>
                  {!recent.length && (
                    <Empty
                      icon={<MessagesSquare />}
                      title="Start a conversation"
                    >
                      <p>Ask a question about your project to begin.</p>
                    </Empty>
                  )}
                  {recent.map((t) => (
                    <button
                      className="listRow"
                      key={t.id}
                      onClick={() => go("chat", t.id)}
                    >
                      <MessageSquare />
                      <span className="clip">{t.title}</span>
                      <small>{when(t.updated_at)}</small>
                      <ChevronRight />
                    </button>
                  ))}
                </section>
              )}
            </div>
          )}
        </main>
      </div>
      {modal && (
        <Modal title={modal} close={() => show("")}>
          {action.error && (
            <p className="error" role="alert">
              {action.error}
            </p>
          )}
          {modal === "Task draft" ? (
            <label>
              Copy this task into your tracker
              <textarea rows={10} readOnly value={draft?.text} />
            </label>
          ) : modal === "Projects" ? (
            <div className="stack">
              {projects.data?.map((p) => (
                <button
                  className="listRow"
                  key={p.id}
                  onClick={() => select(p.id)}
                >
                  <FolderClosed />
                  <span className="clip">{p.name}</span>
                  <ChevronRight />
                </button>
              ))}
              <button className="primary" onClick={() => show("New project")}>
                <Plus />
                New project
              </button>
              {!projects.data?.some((p) => p.demo) && demoButton}
              <button
                disabled={action.busy}
                onClick={() =>
                  confirm(
                    "End every active session for your account, including this one?",
                  ) &&
                  action.run(async () => {
                    await api("auth/logout-all", "POST");
                    location.hash = "";
                    end();
                  })
                }
              >
                <LogOut /> Sign out everywhere
              </button>
            </div>
          ) : modal === "Clear review history" ? (
            <form
              onSubmit={(event) => {
                event.preventDefault();
                const name = new FormData(event.currentTarget).get("name");
                action.run(async () => {
                  await api(root + "clear-reviews", "POST", { name });
                  setDraft(undefined);
                  show("");
                  go("reviews");
                  setHistoryVersion((v) => v + 1);
                });
              }}
            >
              <p>
                Permanently delete all saved reviews, excerpts, feedback and
                follow-up discussions in this project. Documents, chats, tasks,
                exports and backups remain.
              </p>
              <label>
                Type {project?.name} to confirm
                <input name="name" autoComplete="off" required autoFocus />
              </label>
              <button className="danger" disabled={action.busy}>
                Delete reviews permanently
              </button>
            </form>
          ) : (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const name = String(
                  new FormData(e.currentTarget).get("name"),
                ).trim();
                action.run(async () => {
                  const edit = modal === "Project settings";
                  const p = await api<Project>(
                    edit ? root.slice(0, -1) : "projects",
                    edit ? "PATCH" : "POST",
                    { name },
                  );
                  projects.reload();
                  select(p.id);
                });
              }}
            >
              {modal === "Project settings" && usage.data && (
                <p>
                  Account usage · {usage.data.used} of {usage.data.limit}{" "}
                  external operations this hour. Resets at{" "}
                  {new Date(usage.data.resets_at * 1000).toLocaleTimeString()}.
                </p>
              )}
              <label>
                Project name
                <input
                  name="name"
                  required
                  maxLength={120}
                  autoFocus
                  defaultValue={
                    modal === "Project settings" ? project?.name : ""
                  }
                  placeholder="e.g. Nexus OS"
                />
              </label>
              <button disabled={action.busy} className="primary">
                {modal === "New project" ? "Create project" : "Save changes"}
              </button>
              {modal === "Project settings" && (
                <button
                  type="button"
                  onClick={() => show("Clear review history")}
                >
                  Clear review history
                </button>
              )}
              {modal === "Project settings" && (
                <button
                  disabled={action.busy}
                  type="button"
                  className="danger"
                  onClick={() =>
                    confirm("Delete this empty project?") &&
                    action.run(async () => {
                      await api(root.slice(0, -1), "DELETE");
                      projects.reload();
                      select("");
                    })
                  }
                >
                  <Trash2 />
                  Delete empty project
                </button>
              )}
            </form>
          )}
        </Modal>
      )}
    </div>
  );
}
