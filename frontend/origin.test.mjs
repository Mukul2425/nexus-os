import { test } from "node:test";
import assert from "node:assert/strict";
import { trustedRequest } from "./app/origin.ts";

const origin = "https://beta.example.org";
const host = "beta.example.org";
const check = (headers, method = "POST", configured = origin) =>
  trustedRequest(new Headers(headers), "http:", method, configured);

test("pin the HTTPS origin even behind an HTTP upstream", () => {
  assert.ok(check({ host, origin }));
  assert.ok(check({ host }, "GET"));
  assert.ok(!check({ host }));
  assert.ok(!check({ host, origin: "http://" + host }));
  assert.ok(!check({ host, origin, "sec-fetch-site": "cross-site" }));
  assert.ok(
    !check({ host: "other.example.org", origin, "x-forwarded-host": host }),
  );
  assert.ok(!check({ host, origin }, "POST", ""));
  assert.ok(!check({ host, origin }, "POST", "http://" + host));
});

test("keep same-origin local requests working", () => {
  const h = new Headers({ host, origin: "http://" + host });
  assert.ok(trustedRequest(h, "http:", "POST"));
  assert.ok(!trustedRequest(h, "https:", "POST"));
});
