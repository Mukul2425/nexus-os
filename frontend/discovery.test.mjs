import { test } from "node:test";
import assert from "node:assert/strict";
import { inventory, role } from "./app/discovery.ts";
const files = (...paths) =>
  paths.map((path) => ({ path, size: 100, blob_id: "a".repeat(40) }));

test("groups eligible paths by component and language without fetching content", () => {
  const map = inventory(
    files(
      "backend/app/main.py",
      "backend/app/api/chat.py",
      "backend/tests/test_chat.py",
      "web/page.tsx",
      "README.md",
    ),
  );
  assert.deepEqual(map.languages[0], ["Python", 3]);
  assert.deepEqual(
    map.entries.map((r) => r.path),
    ["web/page.tsx", "backend/app/main.py"],
  );
  assert.equal(map.folders.length, 3);
  assert.equal(role("app/api/chat.test.tsx"), "Tests");
  assert.equal(role("src/Contest.java"), "Other");
  assert.equal(role("src/LoginTest.java"), "Tests");
  assert.equal(role("app/models/chat.py"), "Data");
  assert.deepEqual(inventory([]).areas, []);
});

import { recommend } from "./app/discovery.ts";
test("suggestions cover milestones and tests without selecting unrelated files", () => {
  const tree = files(
    "api/auth.py",
    "api/other.py",
    "test_auth.py",
    "docs/login.md",
    "ui/chatPanel.tsx",
    "build/login.js",
  );
  const goals = ["Register accounts", "Save chat messages"];
  const result = recommend(tree, goals, []);
  assert.deepEqual(
    result.map((f) => f.path),
    ["api/auth.py", "ui/chatPanel.tsx", "test_auth.py"],
  );
  assert.deepEqual(recommend(tree, ["No matches here"], []), []);
  assert.deepEqual(
    recommend(tree, goals, ["api/auth.py", "test_auth.py"]).map((f) => f.path),
    ["ui/chatPanel.tsx"],
  );
});
test("respects existing choices and both selection limits", () => {
  const tree = files(
    ...Array.from({ length: 10 }, (_, i) => "auth_" + i + ".py"),
  );
  assert.equal(recommend(tree, ["login"], []).length, 6);
  tree[0].size = 35900;
  assert.equal(recommend(tree, ["login"], [tree[0].path]).length, 1);
  assert.equal(
    recommend(
      tree,
      ["login"],
      tree.slice(1, 7).map((f) => f.path),
    ).length,
    0,
  );
});

test("singular and plural topics retain specific matches alongside related terms", () => {
  const rows = files(
    "api/chat.py",
    "app/conversation.py",
    "src/templating.py",
    "service/messages.py",
  );
  assert.equal(
    recommend(rows, ["Record conversations"], [])[0].path,
    "app/conversation.py",
  );
  assert.equal(
    recommend(rows, ["Render templates"], [])[0].path,
    "src/templating.py",
  );
});

test("wider index candidates preserve manual picks and stay within limits",()=>{
  const tree=files(...Array.from({length:25},(_,i)=>"auth_"+i+".py"));
  const result=recommend(tree,["login"],["auth_0.py"],{bytes:192000,count:16});
  assert.equal(result.length,15);
  assert.ok(result.every(row=>row.path!=="auth_0.py"));
  assert.equal(recommend(tree,["login"],["auth_0.py"],{bytes:230,count:16}).length,1);
});
