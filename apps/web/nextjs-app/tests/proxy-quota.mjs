// Test harness only. Never bypass, reconfigure or generalize a production rate limiter.
import { setTimeout as delay } from "node:timers/promises";

export async function requestWithinProxyQuota({
  send, path, method, expectedStatus, wait = delay, now = Date.now, log = console.log,
}) {
  const response = await send();
  // Only retry known pre-handler proxy rejections on these two quota scopes.
  // An explicitly expected 429 must remain visible to the caller.
  const scopedPost = method === "POST" &&
    (path === "/api/runs" || path.startsWith("/api/runs/") ||
      path === "/api/storage/signed-upload");
  if (response.status !== 429 || expectedStatus === 429 || !scopedPost) return response;

  const limit = response.headers.get("x-ratelimit-limit");
  const remaining = response.headers.get("x-ratelimit-remaining");
  const reset = response.headers.get("x-ratelimit-reset");
  if (!limit || !/^[1-9]\d*$/.test(limit) || remaining !== "0" ||
      !reset || !/^\d+$/.test(reset)) return response;

  const resetAt = Number(reset);
  const current = now();
  // The proxy uses epoch milliseconds and one-minute windows.
  // Bound the delay, reject invalid/stale reset values, and add a small boundary margin.
  if (!Number.isSafeInteger(resetAt) || resetAt < current - 5000 ||
      resetAt > current + 65000) return response;

  const body = await response.clone().json().catch(() => null);
  if (body?.error !== "Rate limit exceeded") return response;

  const waitMs = Math.max(0, resetAt - current) + 250;
  await response.body?.cancel();
  log(`WAIT ${waitMs}ms for proxy quota: ${method} ${path}`);
  await wait(waitMs);

  // Exactly one retry. Never retry network errors, non-proxy 429s,
  // successful mutations, or repeated overload.
  return send();
}
