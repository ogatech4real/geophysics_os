import assert from "node:assert/strict";
import test from "node:test";
import { requestWithinProxyQuota } from "./proxy-quota.mjs";

const now = 1_800_000_000_000;
const quota = (opts = {}) => new Response(
  JSON.stringify(opts.body ?? { error: "Rate limit exceeded" }),
  { status: 429, headers: {
    "content-type": "application/json",
    "x-ratelimit-limit": "20",
    "x-ratelimit-remaining": "0",
    "x-ratelimit-reset": String(now + 1000),
    ...opts.headers,
  } },
);
const ok = () => new Response("{}", { status: 201 });
async function exercise(responses, options = {}) {
  const waits = [];
  let calls = 0;
  const response = await requestWithinProxyQuota({
    send: async () => { assert.ok(calls < responses.length, "Unexpected retry"); return responses[calls++]; },
    path: "/api/runs", method: "POST", expectedStatus: 201,
    wait: async ms => { waits.push(ms); },
    now: () => now, log: () => {},
    ...options,
  });
  return { response, calls, waits };
}

test("pre-handler quota rejection waits for reset and retries exactly once", async () => {
  const r = await exercise([quota(), ok()]);
  assert.equal(r.response.status, 201);
  assert.equal(r.calls, 2);
  assert.deepEqual(r.waits, [1250]);
});

test("successful mutation is never retried", async () => {
  const r = await exercise([ok()]);
  assert.equal(r.response.status, 201);
  assert.equal(r.calls, 1);
  assert.deepEqual(r.waits, []);
});

test("expected quota rejection is preserved", async () => {
  const r = await exercise([quota()], { expectedStatus: 429 });
  assert.equal(r.response.status, 429);
  assert.equal(r.calls, 1);
  assert.deepEqual(r.waits, []);
});

test("only the known proxy POST scopes can retry", async () => {
  for (const opts of [{ method: "GET" }, { path: "/api/projects" }]) {
    const r = await exercise([quota()], opts);
    assert.equal(r.calls, 1);
    assert.deepEqual(r.waits, []);
  }
  for (const path of ["/api/storage/signed-upload", "/api/runs/download-zip"]) {
    const r = await exercise([quota(), ok()], { path });
    assert.equal(r.calls, 2);
  }
});

test("route-specific quota, missing headers and invalid reset fail without retry", async () => {
  for (const opts of [
    { body: { error: "Daily quota exceeded" } },
    { headers: { "x-ratelimit-limit": "" } },
    { headers: { "x-ratelimit-remaining": "1" } },
    { headers: { "x-ratelimit-reset": "oops" } },
    { headers: { "x-ratelimit-reset": String(now + 120000) } },
    { headers: { "x-ratelimit-reset": String(now - 6000) } },
  ]) {
    const r = await exercise([quota(opts)]);
    assert.equal(r.response.status, 429);
    assert.equal(r.calls, 1);
    assert.deepEqual(r.waits, []);
  }
});

test("a repeated 429 is returned without indefinite retries", async () => {
  const r = await exercise([quota(), quota()]);
  assert.equal(r.response.status, 429);
  assert.equal(r.calls, 2);
  assert.deepEqual(r.waits, [1250]);
});

test("network failure is not retried", async () => {
  let calls = 0;
  await assert.rejects(requestWithinProxyQuota({
    send: async () => { calls++; throw new Error("network failure"); },
    path: "/api/runs", method: "POST", expectedStatus: 201,
    wait: async () => assert.fail("Unexpected wait"),
  }), /network failure/);
  assert.equal(calls, 1);
});
