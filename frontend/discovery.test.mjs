import { test } from "node:test";
import assert from "node:assert/strict";
import { inventory, role } from "./app/discovery.ts";
const files = (...paths) => paths.map(path => ({path, size:100, blob_id:"a".repeat(40)}));

test("groups eligible paths by component and language without fetching content", () => {
  const map = inventory(files("backend/app/main.py","backend/app/api/chat.py","backend/tests/test_chat.py","web/page.tsx","README.md"));
  assert.deepEqual(map.languages[0], ["Python",3]);
  assert.deepEqual(map.entries.map(r=>r.path), ["web/page.tsx","backend/app/main.py"]);
  assert.equal(map.folders.length,3);
  assert.equal(role("app/api/chat.test.tsx"),"Tests");
  assert.equal(role("src/Contest.java"),"Other");
  assert.equal(role("src/LoginTest.java"),"Tests");
  assert.equal(role("app/models/chat.py"),"Data");
  assert.deepEqual(inventory([]).areas,[]);
});
