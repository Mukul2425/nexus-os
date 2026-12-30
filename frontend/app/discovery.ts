export type Source = { path: string; size: number; blob_id: string };

const languages = new Map(Object.entries({
  py: "Python", js: "JavaScript", jsx: "JavaScript", ts: "TypeScript",
  tsx: "TypeScript", go: "Go", rs: "Rust", java: "Java", kt: "Kotlin",
  swift: "Swift", rb: "Ruby", vue: "Vue", svelte: "Svelte", sql: "SQL",
  css: "CSS", html: "HTML", c: "C", cpp: "C++", h: "C/C++", cs: "C#",
  md: "Docs", txt: "Text",
}));

export function role(path: string) {
  if (/(^|\/)(__tests__|tests?|specs?)(\/|$)|(^|\/)test_|[._-](spec|test)\./i.test(path) || /[a-z]Tests?\./.test(path)) return "Tests";
  if (/\.(md|txt)$/i.test(path)) return "Docs";
  if (/(^|\/)(api|handlers?|controllers?|routes?|routers?|endpoints?)([/.]|$)/i.test(path)) return "API";
  if (/(^|\/)(models?|database|db|migrations?|repositories)([/.]|$)|\.sql$/i.test(path)) return "Data";
  if (/(^|\/)(services?|domain|core|lib)([/.]|$)/i.test(path)) return "Services";
  if (/\.(jsx|tsx|vue|css|html|svelte)$/i.test(path)) return "UI";
  return "Other";
}

function counts(labels: string[]) {
  const frequencies = new Map<string, number>();
  for (const label of labels) frequencies.set(label, (frequencies.get(label) || 0) + 1);
  return [...frequencies].sort(([a, n], [b, m]) => m - n || a.localeCompare(b));
}

export function inventory(files: Source[]) {
  return {
    languages: counts(files.map(({path}) => languages.get(path.split(".").pop()!.toLowerCase()) || "Other")),
    areas: counts(files.map(({path}) => role(path))),
    folders: counts(files.map(({path}) => path.includes("/") ? path.split("/")[0] + "/" : "(root)")),
    entries: files.filter(({path}) => /(^|\/)(main|server|app|index|manage|page)\.\w+$/i.test(path) && role(path) !== "Tests")
      .sort((a, b) => a.path.length - b.path.length || a.path.localeCompare(b.path))
      .slice(0, 4),
  };
}
