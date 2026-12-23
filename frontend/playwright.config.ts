import { defineConfig } from "@playwright/test";
const python = process.env.NEXUS_PYTHON || ".venv/bin/python";
export default defineConfig({
  testDir: "tests",
  workers: 1,
  timeout: 35000,
  use: {
    baseURL: "http://127.0.0.1:3219",
    channel: process.env.CI ? undefined : "chrome",
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: `cd ../backend && ${python} -m web_test_server`,
      url: "http://127.0.0.1:8219/openapi.json",
    },
    {
      command: "npm run start -- --port 3219",
      env: { NEXUS_API_URL: "http://127.0.0.1:8219" },
      url: "http://127.0.0.1:3219",
    },
  ],
});
