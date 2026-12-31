// Exercise the built app without a live database or AI credentials.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createServer } from "node:net";
import { setTimeout as delay } from "node:timers/promises";

const listener = createServer();
listener.listen(0, "127.0.0.1");
await once(listener, "listening");
const port = listener.address().port;
await new Promise((resolve, reject) => listener.close((error) => error ? reject(error) : resolve()));
const base = "http://127.0.0.1:" + port;
const env = {
  ...process.env,
  NEXT_TELEMETRY_DISABLED: "1",
  NEXT_PUBLIC_SUPABASE_URL: "http://127.0.0.1:9",
  NEXT_PUBLIC_SUPABASE_ANON_KEY: "local-build-only-anon",
  SUPABASE_SERVICE_ROLE_KEY: "local-build-only-service",
  NEXT_PUBLIC_APP_URL: base,
  OPENAI_API_KEY: "",
};

const server = spawn(process.execPath, [
  "node_modules/next/dist/bin/next", "start", "--hostname", "127.0.0.1", "--port", String(port),
], { env, stdio: ["ignore", "pipe", "pipe"] });
let logs = "";
for (const stream of [server.stdout, server.stderr]) {
  stream.on("data", (chunk) => { logs = (logs + chunk.toString()).slice(-16000); });
}
const exited = once(server, "exit");

const checks = [
  { path: "/", status: 200 },
  { path: "/login", status: 200 },
  { path: "/physics", status: 200 },
  { path: "/projects", status: 307, location: "/login", private: true },
  { path: "/runs", status: 307, location: "/login", private: true },
  { path: "/datasets", status: 307, location: "/login", private: true },
  { path: "/api/projects", status: 401, private: true },
  { path: "/api/runs", status: 401, private: true },
  { path: "/api/datasets", status: 401, private: true },
  { path: "/auth/callback", status: 307, location: "/login", private: true },
];

async function get(path) {
  return fetch(base + path, { redirect: "manual", signal: AbortSignal.timeout(10000) });
}

try {
  // Wait for the child to be ready, not for an arbitrary fixed startup delay.
  let ready = false;
  for (let i = 0; i < 40; i++) {
    if (server.exitCode !== null) throw new Error("Next.js exited before startup");
    try {
      const response = await get("/");
      ready = response.status === 200;
      await response.body?.cancel();
      if (ready) break;
    } catch {}
    await delay(250);
  }
  assert.ok(ready, "Next.js did not become ready");

  for (const check of checks) {
    const response = await get(check.path);
    assert.equal(response.status, check.status, check.path + " status");
    if (check.location) {
      const redirect = response.headers.get("location");
      assert.ok(redirect, check.path + " redirect missing");
      assert.equal(new URL(redirect, base).pathname, check.location);
    }
    if (check.private) {
      assert.match(response.headers.get("cache-control") ?? "", /\bno-store\b/i, check.path + " must not be cached");
    }
    await response.body?.cancel();
    console.log("PASS", check.path, response.status);
  }
  console.log("HTTP smoke tests passed:", checks.length);
} catch (error) {
  console.error(logs);
  throw error;
} finally {
  if (server.exitCode === null && server.signalCode === null) server.kill();
  await exited;
}
