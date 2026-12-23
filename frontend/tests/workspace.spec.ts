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
test("registration, restore, logout and login", async ({ page }) => {
  await register(page, "sample");
  const cookie = (await page.context().cookies()).find(
    (c) => c.name === "nexus_session",
  );
  expect(cookie?.httpOnly).toBe(true);
  await page.reload();
  await page.getByRole("button", { name: "Sign out" }).click();
  await page.getByPlaceholder("Your username").fill("sample");
  await page.getByPlaceholder("Your password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
});
