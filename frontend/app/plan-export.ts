import type { Plan } from "./implementation-plan";

export function portable(data: Plan) {
  return {
    schema: 1,
    roadmap: data.roadmap,
    version: data.version,
    source: data.source,
    revision: data.revision,
    sample: data.sample,
    total: data.total,
    skipped: data.skipped,
    nodes: data.nodes,
    gaps: data.gaps,
    imports: data.imports,
    tasks: data.tasks.map(({ note, ...task }) => task),
  };
}

// Keep arbitrary roadmap and model text literal in exported Markdown.
function literal(value: string) {
  return value
    .split(/\r\n?|\n/)
    .map((line) => "    " + line)
    .join("\n");
}

export function markdown(data: Plan) {
  const plan = portable(data);
  return (
    [
      plan.sample ? "# Sample implementation plan" : "# Implementation plan",
      literal(
        `${plan.roadmap} v${plan.version}\n${plan.source} · ${plan.revision}`,
      ),
      `Reviewed ${plan.nodes.length} roadmap lines. Total nonempty lines · ${plan.total ?? "unknown"}`,
      ...(plan.skipped.length
        ? [
            "Outside this review (first 20) · " +
              plan.skipped.map((n) => "L" + n).join(", "),
          ]
        : []),
      "## Work sequence",
      ...plan.tasks.flatMap((t) => [
        `### ${t.stage === null ? "Blocked" : "Stage " + t.stage} · L${t.line} · ${t.priority}`,
        literal(t.milestone),
        ...(t.needs.length
          ? ["Requires " + t.needs.map((n) => "L" + n).join(", ")]
          : []),
        ...t.blockers.map(literal),
        "**Next step**",
        literal(t.next_step),
        "**Acceptance test**",
        literal(t.acceptance),
        ...t.references.map((r) => literal(r.url || "Snapshot L" + r.line)),
      ]),
      "## Gaps",
      ...plan.gaps.map((g) => literal(`L${g.line} · ${g.kind} · ${g.detail}`)),
      "## Dependencies",
      ...plan.nodes
        .filter((n) => n.needs.length)
        .map(
          (n) =>
            `L${n.line} requires ${n.needs.map((l) => "L" + l).join(", ")}`,
        ),
      ...plan.imports.map((e) =>
        literal(`${e.source} L${e.line} → ${e.target}`),
      ),
    ].join("\n\n") + "\n"
  );
}

export function downloadPlan(data: Plan, format: "md" | "json") {
  const body =
    format === "md" ? markdown(data) : JSON.stringify(portable(data), null, 2);
  const mime =
    format === "md" ? "text/markdown;charset=utf-8" : "application/json";
  const url = URL.createObjectURL(new Blob([body], { type: mime }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `implementation-plan-${data.id}.${format}`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
