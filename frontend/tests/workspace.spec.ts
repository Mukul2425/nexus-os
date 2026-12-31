import { test, expect, type Page } from "@playwright/test";
const password = "Offline workspace example 123";
async function register(page: Page, name: string) {
  await page.goto("/");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByPlaceholder("Your username").fill(name);
  await page.getByPlaceholder("At least 15 characters").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeAttached();
}
test("registration, restore, logout, login and guided demo", async ({
  page,
}, info) => {
  await register(page, "sample");
  const cookie = (await page.context().cookies()).find(
    (c) => c.name === "nexus_session",
  );
  expect(cookie?.httpOnly).toBe(true);
  await page.reload();
  await page.getByRole("button", { name: "Sign out" }).click();
  await page.getByPlaceholder("Your username").fill("sample");
  // Keep this UI-only error case outside the shared 15-attempt budget.
  // The API and pilot restore suites send real incorrect passwords.
  await page.route(
    "**/api/auth/login",
    (route) =>
      route.fulfill({
        status: 401,
        json: { error: { message: "Invalid username or password." } },
      }),
    { times: 1 },
  );
  await page.getByPlaceholder("Your password").fill(password + "-wrong");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("form").getByRole("alert")).toContainText(
    "same workspace",
  );
  await page.getByPlaceholder("Your password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  await page.setViewportSize({ width: 1400, height: 1030 });
  await page.getByRole("button", { name: "Explore demo" }).click();
  await expect(page.getByText("Offline trips.md")).toBeVisible();
  await expect(page.getByText("Project health · Sample")).toBeVisible();
  await expect(page.getByText("Missing implementations · 1")).toBeVisible();
  await page.screenshot({ path: info.outputPath("demo.png") });
  await page.getByRole("button", { name: "Weekly report" }).click();
  const weekly = page.getByRole("dialog", { name: "Weekly report" });
  await expect(weekly).toContainText("2 reviews saved");
  await expect(weekly).toContainText("1 completed");
  await expect(weekly).toContainText("1 improved");
  const downloading = page.waitForEvent("download");
  await weekly.getByRole("button", { name: "Download text" }).click();
  const report = await downloading;
  expect(report.suggestedFilename()).toMatch(/^weekly-.*\.txt$/);
  const content = await (
    await import("node:fs/promises")
  ).readFile(await report.path(), "utf8");
  expect(content).toContain("SAMPLE · Weekly progress and risks");
  expect(content).toContain("L4 · Check the saved revision");
  expect(content).not.toContain("write_gpx");
  await weekly.getByRole("button", { name: "Close" }).click();
  await page.getByRole("button", { name: "Open review" }).click();
  await expect(page.getByText("Compare with")).toBeVisible();
  await page.getByRole("button", { name: "Implementation plan" }).click();
  await expect(page.getByText("Stage 2 · Waiting")).toBeVisible();
  await expect(page.getByRole("button", { name: "Draft task" })).toHaveCount(1);
  await page.screenshot({ path: info.outputPath("plan.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await page.setViewportSize({ width: 1400, height: 1030 });
  await page.getByRole("button", { name: "Draft task" }).click();
  await expect(page.locator("textarea")).toHaveValue(/conflict warning/);
  await page.getByLabel("Project settings").click();
  await page.getByText("Clear review history").click();
  await page.getByLabel("Type Trail Notes").fill("Trail Notes · Demo");
  await page.getByText("Delete reviews permanently").click();
  await expect(
    page.getByText(/Start with two project documents/),
  ).toBeVisible();
  await page.getByLabel("Switch project").click();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByText("Sign out everywhere").click();
  await expect(page.getByPlaceholder("Your username")).toBeVisible();
  expect(
    (await page.context().cookies()).some((c) => c.name === "nexus_session"),
  ).toBe(false);
});

async function createProject(page: Page, name: string) {
  await page.getByRole("button", { name: "New project" }).click();
  await page.getByLabel("Project name").fill(name);
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
}
test("switch and rename projects", async ({ page }) => {
  await register(page, "builder");
  await createProject(page, "Atlas");
  await page.getByLabel("Switch project").click();
  await createProject(page, "Orion");
  await page.getByLabel("Project settings").click();
  await page.getByLabel("Project name").fill("Orion II");
  await page.getByText("Save changes").click();
  await expect(page.getByRole("heading", { name: "Orion II" })).toBeVisible();
  await page.getByLabel("Switch project").click();
  await page.getByRole("button", { name: "Atlas" }).click();
  await expect(page.getByRole("heading", { name: "Atlas" })).toBeVisible();
});
test("stream and reopen a conversation", async ({ page }) => {
  await register(page, "writer");
  await createProject(page, "Research");
  await page.getByText("New chat", { exact: true }).click();
  await page.getByLabel("Message Nexus").fill("Which database?");
  await page.getByLabel("Send message").click();
  await expect(page.getByLabel("Delete chat")).toBeVisible();
  await page.reload();
  await expect(page.locator("article").getByText("SQLite")).toBeVisible();
});
async function nav(page: Page, label: string) {
  await page
    .locator("nav")
    .getByRole("button", { name: label, exact: true })
    .click();
}
async function upload(page: Page, name: string, content: string) {
  await page.getByText("Upload document", { exact: true }).click();
  await page.locator('input[type="file"]').setInputFiles({
    name,
    mimeType: "text/plain",
    buffer: Buffer.from(content),
  });
  await page.getByRole("button", { name: "Upload", exact: true }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}
test("documents, saved passages and memory management", async ({ page }) => {
  await register(page, "pilot");
  await createProject(page, "Library test");
  await nav(page, "Documents");
  await upload(page, "stack.md", "We need SQLite.");
  await nav(page, "Chat");
  await page.getByLabel("Message Nexus").fill("Which DB?");
  await page.getByLabel("Send message").click();
  await page.getByRole("button", { name: /stack.md · v1/ }).click();
  await expect(page.getByText("We need SQLite.")).toBeVisible();
  await page.keyboard.press("Escape");
  await nav(page, "Documents");
  await page.getByText("stack.md").click();
  await page.getByText("Upload new version").click();
  await page.locator('input[type="file"]').setInputFiles({
    name: "stack.md",
    mimeType: "text/plain",
    buffer: Buffer.from("New version"),
  });
  await page.getByText("Save version").click();
  await expect(page.getByText("v2", { exact: true })).toBeVisible();
  await nav(page, "Memory");
  await page.getByRole("button", { name: "Add memory" }).click();
  await page.getByLabel("Memory text").fill("Project uses SQLite.");
  await page.getByText("Save memory").click();
  await page.getByText("Project uses SQLite.").click();
  await page.getByLabel("Memory text").fill("Prefer SQLite for now.");
  await page.getByText("Save memory").click();
  await page.getByText("Prefer SQLite for now.").click();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByText("Delete memory").click();
  await expect(page.getByText("No memories yet")).toBeVisible();
});
test("save and reopen a task and an evidence-backed review", async ({
  page,
}, info) => {
  await register(page, "reviewer");
  await createProject(page, "Nexus OS · Test data");
  await nav(page, "Decisions");
  await page.getByRole("button", { name: "Record decision" }).click();
  await page
    .getByLabel("Decision", { exact: true })
    .fill("Keep GitHub read only");
  await page.getByLabel("Reason").fill("Pilot constraint");
  await page.getByRole("button", { name: "Save decision" }).click();
  await expect(page.getByText("Active", { exact: true })).toBeVisible();
  for (const statement of ["Enable sync", "Disable sync"]) {
    await page.getByRole("button", { name: "Record decision" }).click();
    await page.getByLabel("Decision", { exact: true }).fill(statement);
    await page.getByRole("button", { name: "Save decision" }).click();
  }
  await expect(
    page.getByRole("heading", { name: "Potential conflicts" }),
  ).toBeVisible();
  await page
    .locator("article")
    .filter({ hasText: "Disable sync" })
    .getByText("Archive", { exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Potential conflicts" }),
  ).toHaveCount(0);
  await nav(page, "Tasks");
  await page.locator("textarea").fill("Help plan the pilot");
  await page.getByRole("button", { name: "Run task" }).click();
  await expect(page.getByText("Task completed.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Task completed.")).toBeVisible();
  await nav(page, "Reviews");
  await page.getByText("New review").click();
  await page.getByText("Load Nexus example").click();
  await page.getByLabel(/Keep GitHub read only/).check();
  let originalId = "";
  await page.route("**/api/projects/*/reviews", async (route) => {
    if (route.request().method() !== "POST" || originalId)
      return route.continue();
    const response = await route.fetch();
    originalId = (await response.json()).id;
    await route.abort("failed");
  });
  await page.getByText("Run review").click();
  await page.getByText("Retry review").click();
  await expect(page).toHaveURL(new RegExp(originalId + "$"));
  expect(originalId).toBeTruthy();
  await expect(
    page.getByText("Decision · Keep GitHub read only"),
  ).toBeVisible();
  await page.locator("summary").first().click();
  await expect(page.locator("pre").first()).toContainText("Nexus OS");
  await page
    .getByPlaceholder("Add your assessment")
    .first()
    .fill("Verify on staging");
  await page.getByText("Accept", { exact: true }).first().click();
  await expect(page.getByText("Accepted", { exact: true })).toBeVisible();
  await page.reload();
  await expect(
    page.getByPlaceholder("Add your assessment").first(),
  ).toHaveValue("Verify on staging");
  await page.getByRole("button", { name: "Implementation plan" }).click();
  await expect(
    page.getByRole("heading", { name: "Work sequence" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Coverage and gaps" }),
  ).toBeVisible();
  for (const format of ["Markdown", "JSON"]) {
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: "Plan " + format }).click();
    const stream = await (await pending).createReadStream();
    let content = "";
    for await (const chunk of stream) content += chunk.toString();
    expect(content).not.toContain("Verify on staging");
    if (format === "JSON") expect(JSON.parse(content).tasks[0].stage).toBe(1);
    else expect(content).toContain("Acceptance test");
  }
  await page.getByRole("button", { name: "Back to review" }).click();
  await page.getByText("Evaluate review").click();
  await page
    .getByLabel("Evidence for line")
    .first()
    .selectOption("insufficient");
  await page.getByLabel("Decision impact").selectOption("ignored");
  await page.getByLabel("How useful").selectOption("mixed");
  await page.getByLabel("Usual process").fill("30");
  await page.getByLabel("With Nexus").fill("18");
  await page.getByLabel("I acted on").check();
  await page.getByLabel("Private feedback").fill("Private note");
  await page.getByText("Save evaluation").click();
  await expect(
    page.getByRole("heading", { name: "Private pilot" }),
  ).toBeVisible();
  await expect(page.getByText("40%", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 1400, height: 1010 });
  await expect(page.locator(".listRow").first()).toContainText("Evaluated");
  await page.screenshot({ path: info.outputPath("pilot.png") });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await page.setViewportSize({ width: 1280, height: 800 });
  const exporting = page.waitForEvent("download");
  await page.getByText("Export summary").click();
  const summary = await (await exporting).createReadStream();
  let aggregate = "";
  for await (const chunk of summary) aggregate += chunk.toString();
  expect(aggregate).not.toContain("Private note");
  expect(JSON.parse(aggregate).actions_reported).toBe(1);
  await page.locator(".listRow").first().click();
  await expect(page.getByLabel("Evidence for line").first()).toHaveValue(
    "insufficient",
  );
  await expect(page.getByLabel("Decision impact")).toHaveValue("ignored");
  await expect(page.getByLabel("Private feedback")).toHaveValue("Private note");
  await page.getByText("Open report").click();
  const download = page.waitForEvent("download");
  await page.getByText("Export Markdown").click();
  expect((await download).suggestedFilename()).toMatch(/review-.*\.md/);
  await page.getByRole("button", { name: "All reviews" }).click();
  await page.getByRole("button", { name: "New review" }).click();
  await page.getByText("Load Nexus example").click();
  await page.getByText("Run review").click();
  await expect(page.getByText("Changes since review")).toBeVisible();
  await expect(page.getByText("unchanged", { exact: true })).toHaveCount(3);
  await expect(
    page.getByText(/Earlier · accepted Verify on staging/),
  ).toBeVisible();
  await page.getByRole("button", { name: "Open earlier review" }).click();
  await expect(
    page.getByPlaceholder("Add your assessment").first(),
  ).toHaveValue("Verify on staging");
  await page.getByRole("button", { name: "Draft task" }).first().click();
  await expect(page.locator("textarea")).toHaveValue(/Verify on staging/);
  await expect(page.getByRole("button", { name: "Run task" })).toBeEnabled();
  await nav(page, "Overview");
  await expect(page.getByText("Latest review", { exact: true })).toBeVisible();
  await expect(page.locator(".trend")).toHaveCount(2);
  await expect(page.locator(".priority")).toHaveCount(2);
  await page.setViewportSize({ width: 1400, height: 1050 });
  await page.mouse.move(0, 0);
  await page.screenshot({ path: info.outputPath("progress.png") });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await page.getByRole("button", { name: "Open review", exact: true }).click();
  await expect(page.getByText("Changes since review")).toBeVisible();
});
test("mobile navigation and project review layout", async ({ page }, info) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/");
  await expect(page.getByText("Welcome back")).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: info.outputPath("login.png") });
  await register(page, "mobile");
  await createProject(page, "Nexus OS · Test data");
  await page.getByRole("button", { name: "New chat" }).click();
  await page
    .getByLabel("Message Nexus")
    .fill("Which database powers our pilot?");
  await page.getByLabel("Send message").click();
  await expect(page.getByLabel("Delete chat")).toBeVisible();
  await nav(page, "Overview");
  await expect(
    page
      .locator("main")
      .getByRole("button", { name: /Which database powers our pilot/ }),
  ).toBeVisible();
  await page.screenshot({ path: info.outputPath("overview.png") });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: info.outputPath("mobile.png") });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await page.getByLabel("Open navigation").click();
  await nav(page, "Reviews");
  await page.getByRole("button", { name: "New review" }).click();
  await page.getByText("Load Nexus example").click();
  await page.getByText("Run review").click();
  await expect(page.getByText("Export Markdown")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await page.screenshot({ path: info.outputPath("report.png") });
});
test("choose a GitHub revision and disconnect", async ({ page }, info) => {
  await register(page, "maintainer");
  await createProject(page, "Demo");

  await nav(page, "GitHub");
  await page.getByLabel("Owner and repository").fill("team/demo");
  await page.getByRole("button", { name: "Connect repository" }).click();
  await page.getByRole("combobox", { name: "Branch" }).selectOption("develop");
  await page.getByRole("button", { name: "Browse files" }).click();
  await expect(
    page.getByRole("heading", { name: "Repository map" }),
  ).toBeVisible();
  await expect(page.getByText(/Python 1/)).toBeVisible();
  await page.getByLabel("src/demo.py").check();
  await expect(page.getByText(/1\/6 files/)).toBeVisible();
  await page.screenshot({
    path: info.outputPath("github.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await page.getByLabel("Roadmap file").setInputFiles({
    name: "plan.md",
    mimeType: "text/plain",
    buffer: Buffer.from("Implement demo"),
  });
  await page.getByRole("button", { name: "Upload roadmap" }).click();
  await page.getByLabel("src/demo.py").uncheck();
  await page.getByLabel("Implement demo").check();
  await expect(page.getByRole("button", { name: "Run review" })).toBeDisabled();
  await page.getByRole("button", { name: "Add suggestions (1)" }).click();
  await expect(page.getByLabel("src/demo.py")).toBeChecked();
  await page.getByRole("button", { name: "Run review" }).click();
  await expect(page.getByText(/team\/demo · develop/)).toBeVisible();
  const report = page.url();
  await page.getByText("Check for changes").click();
  await expect(page.getByText(/L1 · Changed citation/)).toBeVisible();
  await page.getByText("Show commit summary").click();
  await expect(page.getByText(/Complete the demo/)).toBeVisible();
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.getByRole("button", { name: "Review branch again" }).click();
  await page.getByRole("button", { name: "Browse files" }).click();
  await expect(page.getByLabel("src/demo.py")).toBeChecked();
  await expect(page.getByText("Changed", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Compare commits on GitHub" }),
  ).toHaveAttribute(
    "href",
    "https://github.com/team/demo/compare/" +
      "a".repeat(40) +
      ".." +
      "c".repeat(40),
  );
  await page.getByRole("button", { name: "Reuse roadmap selection" }).click();
  await expect(page.getByLabel("Implement demo")).toBeChecked();
  await page.getByRole("button", { name: "Run review" }).click();
  await expect(page.getByText("completed", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "cccccccccccc" })).toBeVisible();
  await page.getByRole("button", { name: "Review branch again" }).click();
  await page.getByRole("button", { name: "Browse files" }).click();
  await expect(page.getByText("Unchanged", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Reuse roadmap selection" }).click();
  await page.getByRole("button", { name: "Guided review" }).click();
  await page.getByRole("button", { name: "Index and preview" }).click();
  await expect(page.getByText("Indexed 1 of 1 eligible files")).toBeVisible();
  await page.getByText("Search indexed code", { exact: true }).click();
  await page.getByLabel("Search indexed code").fill("demo");
  await page.getByRole("button", { name: "Find matches" }).click();
  await expect(
    page.getByRole("link", { name: "src/demo.py · L1" }),
  ).toBeVisible();
  await page.getByText("Search indexed code", { exact: true }).click();
  await page.getByText("src/demo.py · 4 lines").click();
  await expect(page.locator(".guided pre").last()).toContainText(
    "return project.save(findings)",
  );
  await page
    .locator(".guided")
    .screenshot({ path: info.outputPath("guided.png") });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(
    page.evaluate(() => document.documentElement.scrollWidth),
  ).resolves.toBe(390);
  await page.getByRole("button", { name: "Review these excerpts" }).click();
  await expect(page.getByText("Guided review · excerpts only")).toBeVisible();
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(report);
  await page.getByText("Check for changes").click();
  await page.getByText("Reassess affected lines").click();
  await expect(page.getByText(/Focused reassessment/)).toBeVisible();
  await page.getByText("Open source review").click();
  await expect(page).toHaveURL(report);
  await nav(page, "GitHub");
  await page.getByRole("button", { name: "Disconnect" }).click();
  await expect(page.getByLabel("Owner and repository")).toBeVisible();
  await page.goto(report);
  await page.reload();
  await page
    .getByLabel("Follow-up question")
    .fill("What evidence should I verify?");
  await page.getByRole("button", { name: "Ask Nexus" }).click();
  await expect(
    page.getByText("Check the saved implementation excerpt."),
  ).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Roadmap L1" }).click();
  await page.getByText(/Snapshot evidence/).click();
  await expect(
    page.getByRole("link", { name: "src/demo.py · L1" }),
  ).toHaveAttribute(
    "href",
    "https://github.com/team/demo/blob/" + "a".repeat(40) + "/src/demo.py#L1",
  );
  const event = page.waitForEvent("download");
  await page.getByText("Export Markdown").click();
  const markdown = await (await event).createReadStream();
  let result = "";
  for await (const chunk of markdown) result += chunk.toString();
  expect(result).toContain(
    "https://github.com/team/demo/blob/" + "a".repeat(40) + "/src/demo.py#L1",
  );
  await page.route(
    "**/api/auth/mode",
    (route) => route.fulfill({ status: 503, json: {} }),
    { times: 1 },
  );
  await page.reload();
  await expect(
    page.getByText(/Could not verify which workspace/),
  ).toBeVisible();
  await page.route("**/api/auth/mode", (route) =>
    route.fulfill({ json: { preview: true } }),
  );
  await page.getByRole("button", { name: "Retry connection" }).click();
  await nav(page, "GitHub");
  await expect(page.getByLabel(/Fine-grained token/)).toHaveCount(0);
  await page.getByLabel("Owner and repository").fill("team/demo");
  await page.getByRole("button", { name: "Connect repository" }).click();
  await page.getByRole("combobox", { name: "Branch" }).selectOption("develop");
  await page.getByRole("button", { name: "Browse files" }).click();
  await page.getByLabel("What should the code do?").fill("Implement demo");
  await page.getByRole("button", { name: "Index and preview" }).click();
  await expect(
    page.getByRole("button", { name: "Download evidence" }),
  ).toBeVisible();
  await expect(page.getByText("Review these excerpts")).toHaveCount(0);
  await page.getByText("src/demo.py · 4 lines").click();
  await page
    .locator(".guided")
    .screenshot({ path: info.outputPath("beta.png") });
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download evidence" }).click();
  expect((await download).suggestedFilename()).toBe(
    "evidence-cccccccccccc.json",
  );
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(
    page.evaluate(() => document.documentElement.scrollWidth),
  ).resolves.toBe(390);
});
test("session bridge rejects foreign requests", async ({ request }) => {
  expect((await request.get("/api/projects")).status()).toBe(403);
  expect(
    (
      await request.post("/api/projects", {
        headers: { "X-Nexus-Client": "workspace" },
        data: "x".repeat(1200001),
      })
    ).status(),
  ).toBe(413);
  for (const origin of [
    "https://elsewhere.invalid",
    "null",
    "https://127.0.0.1:3219",
  ]) {
    const response = await request.post("/api/auth/logout", {
      headers: { "X-Nexus-Client": "workspace", Origin: origin },
    });
    expect(response.status()).toBe(403);
  }
});
