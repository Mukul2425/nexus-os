"use client";
import { useState, useEffect, type FormEvent } from "react";
import {
  ArrowRight,
  Eye,
  EyeOff,
  LockKeyhole,
  UserRound,
  ShieldCheck,
} from "lucide-react";
import Workspace from "./workspace";
import Landscape from "./landscape";
import { api, useData, RequestError, type User } from "./api";
import { Brand, Loading } from "./ui";

export default function Home() {
  const mode = useData<{ preview: boolean }>("auth/mode");
  const preview = !!mode.data?.preview;
  const [user, setUser] = useState<User | null>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [signup, register] = useState(false);
  const [show, reveal] = useState(false);
  useEffect(() => {
    const end = () => {
      setUser(null);
      register(false);
      reveal(false);
    };
    window.addEventListener("session-ended", end);
    const c = new AbortController();
    api<User>("auth/me", "GET", undefined, c.signal)
      .then(setUser)
      .catch((e) => {
        if (!c.signal.aborted) {
          end();
          if (e.status !== 401) setError(e.message);
        }
      });
    return () => {
      c.abort();
      window.removeEventListener("session-ended", end);
    };
  }, []);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true);
    setError("");
    try {
      if (signup) {
        await api("auth/register", "POST", data);
        delete data.invite;
        register(false);
      }
      await api("auth/login", "POST", data);
      setUser(await api<User>("auth/me"));
    } catch (e) {
      const message = (e as Error).message;
      setError(
        e instanceof RequestError && e.status === 401
          ? message +
              (preview
                ? " Use your beta account. Your local login is separate."
                : " Check that you opened the same workspace. The demo and connected app have separate accounts.")
          : message,
      );
    } finally {
      setBusy(false);
    }
  }
  if (mode.error)
    return (
      <main className="auth">
        <section className="entry">
          <Brand />
          <div className="stack">
            <p role="alert">Could not verify which workspace is available.</p>
            <button onClick={() => location.reload()}>Retry connection</button>
          </div>
        </section>
      </main>
    );
  if (user === undefined || !mode.data) return <Loading />;
  if (user)
    return (
      <Workspace preview={preview} user={user} end={() => setUser(null)} />
    );
  return (
    <main className="auth">
      <section className="entry">
        <Brand />
        <form onSubmit={submit}>
          <div className="stack welcome">
            <h1>{signup ? "Create your account" : "Welcome back"}</h1>
            {preview ? (
              <p>
                Invitation-only beta · Separate account. Use sample data or
                public code. No Gemini calls.
              </p>
            ) : (
              <p>
                {signup
                  ? "Set up your private Nexus workspace."
                  : "Sign in to your Nexus workspace."}
              </p>
            )}
          </div>
          <label>
            Username
            <div className="field">
              <UserRound />
              <input
                required
                name="username"
                placeholder="Your username"
                autoComplete="username"
                minLength={3}
                maxLength={64}
                pattern="[a-zA-Z0-9_.\-]+"
                title="Use letters, numbers, underscores, periods or hyphens"
              />
            </div>
          </label>
          <label>
            Password
            <div className="field">
              <LockKeyhole />
              <input
                required
                type={show ? "text" : "password"}
                name="password"
                placeholder={
                  signup ? "At least 15 characters" : "Your password"
                }
                autoComplete={signup ? "new-password" : "current-password"}
                minLength={15}
                maxLength={256}
              />
              <button
                type="button"
                className="icon"
                aria-label={show ? "Hide password" : "Show password"}
                onClick={() => reveal(!show)}
              >
                {show ? <EyeOff /> : <Eye />}
              </button>
            </div>
          </label>
          {signup && (
            <>
              <small>Use 15–256 characters for your password.</small>
              <label>
                {preview ? "Beta invitation" : "Beta invitation (if required)"}
                <input
                  type="password"
                  name="invite"
                  required={preview}
                  autoComplete="off"
                  placeholder="Invitation code"
                />
              </label>
            </>
          )}
          {error && (
            <div role="alert" className="error">
              {error}
            </div>
          )}
          <button className="primary" disabled={busy}>
            {busy ? "Please wait…" : signup ? "Create account" : "Sign in"}{" "}
            <ArrowRight />
          </button>
          <div className="row switch">
            <span>{signup ? "Already have an account?" : "New to Nexus?"}</span>
            <button
              className="plain"
              type="button"
              disabled={busy}
              onClick={() => {
                register(!signup);
                setError("");
                reveal(false);
              }}
            >
              {signup ? "Sign in" : "Create account"}
            </button>
          </div>
        </form>
        <small className="row">
          <ShieldCheck />
          Private workspace
        </small>
      </section>
      <aside className="art">
        <Landscape />
        <div>
          <span>01 / PROJECT WORKSPACE</span>
          <h2>
            Pick up where
            <br />
            you left off.
          </h2>
        </div>
      </aside>
    </main>
  );
}
