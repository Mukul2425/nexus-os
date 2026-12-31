export type Source = { path: string; size: number; blob_id: string };

const languages = new Map(
  Object.entries({
    py: "Python",
    js: "JavaScript",
    jsx: "JavaScript",
    ts: "TypeScript",
    tsx: "TypeScript",
    go: "Go",
    rs: "Rust",
    java: "Java",
    kt: "Kotlin",
    swift: "Swift",
    rb: "Ruby",
    vue: "Vue",
    svelte: "Svelte",
    sql: "SQL",
    css: "CSS",
    html: "HTML",
    c: "C",
    cpp: "C++",
    h: "C/C++",
    cs: "C#",
    md: "Docs",
    txt: "Text",
  }),
);

export function role(path: string) {
  if (
    /(^|\/)(__tests__|tests?|specs?)(\/|$)|(^|\/)test_|[._-](spec|test)\./i.test(
      path,
    ) ||
    /[a-z]Tests?\./.test(path)
  )
    return "Tests";
  if (/\.(md|txt)$/i.test(path)) return "Docs";
  if (
    /(^|\/)(api|handlers?|controllers?|routes?|routers?|endpoints?)([/.]|$)/i.test(
      path,
    )
  )
    return "API";
  if (
    /(^|\/)(models?|database|db|migrations?|repositories)([/.]|$)|\.sql$/i.test(
      path,
    )
  )
    return "Data";
  if (/(^|\/)(services?|domain|core|lib)([/.]|$)/i.test(path))
    return "Services";
  if (/\.(jsx|tsx|vue|css|html|svelte)$/i.test(path)) return "UI";
  return "Other";
}

function counts(labels: string[]) {
  const frequencies = new Map<string, number>();
  for (const label of labels)
    frequencies.set(label, (frequencies.get(label) || 0) + 1);
  return [...frequencies].sort(([a, n], [b, m]) => m - n || a.localeCompare(b));
}

export function inventory(files: Source[]) {
  return {
    languages: counts(
      files.map(
        ({ path }) =>
          languages.get(path.split(".").pop()!.toLowerCase()) || "Other",
      ),
    ),
    areas: counts(files.map(({ path }) => role(path))),
    folders: counts(
      files.map(({ path }) =>
        path.includes("/") ? path.split("/")[0] + "/" : "(root)",
      ),
    ),
    entries: files
      .filter(
        ({ path }) =>
          /(^|\/)(main|server|app|index|manage|page)\.\w+$/i.test(path) &&
          role(path) !== "Tests",
      )
      .sort(
        (a, b) => a.path.length - b.path.length || a.path.localeCompare(b.path),
      )
      .slice(0, 4),
  };
}

const aliases = new Map([
  ["templating", "template"],
  ["register", "auth"],
  ["registration", "auth"],
  ["login", "auth"],
  ["authentication", "auth"],
  ["signup", "auth"],
  ["logout", "auth"],
  ["conversation", "chat"],
  ["message", "chat"],
  ["embedding", "rag"],
  ["retrieval", "rag"],
  ["memories", "memory"],
  ["repo", "repository"],
  ["repositories", "repository"],
  ["upload", "document"],
  ["indexing", "rag"],
]);
const common = new Set(
  "and the with from this that for are into can use add allow enable implement support make test tests spec src app backend frontend file files service services user users".split(
    " ",
  ),
);
function words(text: string) {
  const parts =
    text
      .replace(/([a-z])([A-Z])/g, "$1 $2")
      .toLowerCase()
      .match(/[a-z0-9]+/g) || [];
  const terms = new Set<string>();
  for (const part of parts) {
    if (part.length <= 2 || common.has(part)) continue;
    const stem =
      part.length > 4 && part.endsWith("s") && !part.endsWith("ss")
        ? part.slice(0, -1)
        : part;
    terms.add(stem);
    const related = aliases.get(part) || aliases.get(stem);
    if (related) terms.add(related);
  }
  return terms;
}

export function recommend(
  files: Source[],
  milestones: string[],
  selected: string[],
  limits = { bytes: 36000, count: 6 },
) {
  const goals = milestones.map((m) => words(m.replace(/\[[^\]]*\]/g, " ")));
  const wanted = new Set(goals.flatMap((s) => [...s]));
  const existing = new Set(selected);
  let room = limits.bytes;
  const candidates: (Source & {
    score: number;
    matches: string[];
    area: string;
  })[] = [];
  for (const file of files) {
    if (existing.has(file.path)) {
      room -= file.size;
      continue;
    }
    const area = role(file.path);
    if (
      area === "Docs" ||
      /(^|\/)(vendor|dist|generated|build|node_modules)\//i.test(file.path)
    )
      continue;
    const stem = file.path.replace(/\.[^.]+$/, "");
    const leaf = words(stem.split("/").pop()!);
    const matches = [...words(stem)].filter((t) => wanted.has(t));
    if (!matches.length) continue;
    const score = matches.reduce((n, t) => n + (leaf.has(t) ? 6 : 1), 0);
    candidates.push({ ...file, area, matches, score });
  }
  candidates.sort(
    (a, b) =>
      b.score - a.score || a.size - b.size || a.path.localeCompare(b.path),
  );
  const result: typeof candidates = [];
  function take(file?: (typeof candidates)[number]) {
    if (
      !file ||
      result.includes(file) ||
      file.size > room ||
      result.length + existing.size >= limits.count
    )
      return;
    result.push(file);
    room -= file.size;
  }
  // Give each selected line a chance before filling the remaining slots.
  for (const goal of goals) {
    if (result.some((f) => f.matches.some((t) => goal.has(t)))) continue;
    take(
      candidates.find(
        (f) =>
          f.area !== "Tests" &&
          f.size <= room &&
          f.matches.some((t) => goal.has(t)),
      ),
    );
  }
  take(candidates.find((f) => f.area === "Tests" && f.size <= room));
  for (const file of candidates) {
    if (result.length + existing.size >= limits.count) break;
    take(file);
  }
  return result;
}
