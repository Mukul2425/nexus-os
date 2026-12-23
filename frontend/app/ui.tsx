"use client";
import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

export function Brand() {
  return (
    <div className="brand">
      <svg width="32" height="32" viewBox="0 0 40 40" aria-hidden>
        <rect width="40" height="40" rx="11" fill="var(--accent)" />
        <path d="M8 30V10h6l12 13V10h6v20h-6L14 17v13z" fill="white" />
      </svg>
      Nexus <span>OS</span>
    </div>
  );
}

export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog aria-label={title} ref={ref} onCancel={close}>
      <header className="row between">
        <h2>{title}</h2>
        <button className="icon" aria-label="Close" onClick={close}>
          <X />
        </button>
      </header>
      {children}
    </dialog>
  );
}

export function Empty({
  icon,
  title,
  children,
}: {
  icon: ReactNode;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="empty">
      <div className="symbol">{icon}</div>
      <h3>{title}</h3>
      {children}
    </div>
  );
}

export function when(value: string) {
  return new Date(
    /[Z+]|-\d\d:\d\d$/.test(value) ? value : value + "Z",
  ).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function Loading({ label = "Opening workspace" }: { label?: string }) {
  return (
    <div className="busy" role="status">
      <span className="spinner" />
      {label}…
    </div>
  );
}
