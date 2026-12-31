import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { inventory, recommend } from "./app/discovery.ts";

const trees = JSON.parse(readFileSync(0, "utf8"));
let eligible = 0,
  found = 0,
  count = 0;
for (const { repo, files, queries } of trees) {
  console.log(repo, files.length, "eligible files");
  for (const [goal, expected] of queries) {
    const picks = recommend(files, [goal], []);
    assert.ok(
      picks.length <= 6 && picks.reduce((sum, f) => sum + f.size, 0) <= 36000,
    );
    const index = picks.findIndex((f) => f.path === expected);
    const available = files.some((f) => f.path === expected);
    count++;
    eligible += Number(available);
    found += Number(index >= 0);
    console.log(
      goal,
      index >= 0 ? "rank " + (index + 1) : available ? "miss" : "ineligible",
    );
  }
}
console.log({ count, eligible, found });
const large = Array.from({ length: 10000 }, (_, i) => ({
  path: "src/module_" + i + "/auth.ts",
  size: 900,
  blob_id: "a".repeat(40),
}));
const times = [];
for (let i = 0; i < 11; i++) {
  const start = performance.now();
  inventory(large);
  const picks = recommend(large, ["Register accounts", "Account login"], []);
  assert.equal(picks.length, 6);
  times.push(performance.now() - start);
}
console.log("10k paths, median ms", times.sort((a, b) => a - b)[5].toFixed(1));
