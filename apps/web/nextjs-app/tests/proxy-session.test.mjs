import assert from "node:assert/strict";
import { test } from "node:test";
import { NextRequest, NextResponse } from "next/server.js";
import { createProxySessionBridge } from "../src/lib/supabase/proxy-session.ts";

const cacheHeaders = {
  "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
  "Expires": "0",
  "Pragma": "no-cache",
};

function makeBridge() {
  const request = new NextRequest("http://localhost/projects", {
    headers: { cookie: "session=stale; other=keep" },
  });
  return { request, bridge: createProxySessionBridge(request) };
}

test("session writes update request cookies, forwarded Cookie header and outgoing cookies", async () => {
  const { request, bridge } = makeBridge();
  assert.equal((await bridge.cookies.getAll()).find((c) => c.name === "session").value, "stale");
  await bridge.cookies.setAll([{ name: "session", value: "fresh", options: { path: "/", httpOnly: true, sameSite: "lax" } }], cacheHeaders);
  assert.equal(request.cookies.get("session").value, "fresh");
  assert.match(bridge.response.headers.get("x-middleware-request-cookie"), /session=fresh/);
  assert.match(bridge.response.headers.get("x-middleware-request-cookie"), /other=keep/);
  assert.equal(bridge.response.cookies.get("session").value, "fresh");
  assert.match(bridge.response.headers.get("set-cookie"), /HttpOnly/i);
  assert.equal(bridge.response.headers.get("cache-control"), cacheHeaders["Cache-Control"]);
});

test("multiple writes keep earlier cookies and cache headers when the SDK sends no new headers", async () => {
  const { bridge } = makeBridge();
  await bridge.cookies.setAll([{ name: "session", value: "fresh", options: { path: "/" } }], cacheHeaders);
  await bridge.cookies.setAll([{ name: "session.1", value: "chunk", options: { path: "/" } }], {});
  assert.equal(bridge.response.cookies.get("session").value, "fresh");
  assert.equal(bridge.response.cookies.get("session.1").value, "chunk");
  assert.equal(bridge.response.headers.get("cache-control"), cacheHeaders["Cache-Control"]);
});

test("alternate redirect and throttled responses retain cookie updates and no-cache headers", async () => {
  const { bridge } = makeBridge();
  await bridge.cookies.setAll([{ name: "session", value: "", options: { path: "/", maxAge: 0 } }], cacheHeaders);
  for (const response of [
    NextResponse.redirect("http://localhost/login"),
    NextResponse.json({ error: "Rate limit exceeded" }, { status: 429 }),
  ]) {
    const result = bridge.applyTo(response);
    assert.equal(result.cookies.get("session").maxAge, 0);
    assert.equal(result.headers.get("cache-control"), cacheHeaders["Cache-Control"]);
    assert.equal(result.headers.get("expires"), "0");
    assert.equal(result.headers.get("pragma"), "no-cache");
  }
});

test("per-request isolation prevents previous session cookies appearing in another response", async () => {
  const { bridge } = makeBridge();
  await bridge.cookies.setAll([{ name: "session", value: "fresh", options: { path: "/" } }], cacheHeaders);
  const second = createProxySessionBridge(new NextRequest("http://localhost/projects"));
  assert.equal(second.response.cookies.getAll().length, 0);
  assert.deepEqual(await second.cookies.getAll(), []);
});
