// CI-only loopback fault injection; never modify the worker or a hosted service.
import assert from "node:assert/strict";
import { createServer, request } from "node:http";
import { once } from "node:events";

export async function createWorkerProxy(origin) {
  const target = new URL(origin);
  assert.equal(target.protocol, "http:");
  assert.equal(target.hostname, "127.0.0.1");
  assert.ok(target.port && target.pathname === "/" && !target.username && !target.password
    && !target.search && !target.hash, "Expected a bare loopback origin");
  let fault = null, armed = false, held = null, claimed = null;
  const pending = new Set();
  const rejected = {database:0, storage:0, claims:0, input:0};
  const server = createServer((req, res) => {
    const path = req.url;
    if (!path?.startsWith("/") || path.startsWith("//")) {
      res.writeHead(400).end();
      return;
    }
    if ((fault === "database" && path.startsWith("/rest/v1/")) ||
        (fault === "storage" && path.startsWith("/storage/v1/"))) {
      rejected[fault]++;
      if (path === "/rest/v1/rpc/lock_next_job") rejected.claims++;
      if (path.startsWith("/storage/v1/object/datasets-input/")) rejected.input++;
      req.resume();
      res.writeHead(503, {"content-type":"application/json"}).end('{"error":"disposable fault"}');
      return;
    }
    const upstream = request({
      hostname:target.hostname, port:target.port, path, method:req.method,
      headers:{...req.headers, host:target.host, connection:"close", "accept-encoding":"identity"},
    }, response => {
      response.on("error", () => res.destroy());
      if (armed && req.method === "POST" && path === "/rest/v1/rpc/lock_next_job"
          && response.statusCode === 200) {
        const chunks = [];
        let size = 0;
        response.on("data", chunk => {
          size += chunk.length;
          if (size > 1024 * 1024) response.destroy();
          else chunks.push(chunk);
        });
        response.on("end", () => {
          const bytes = Buffer.concat(chunks);
          let rows;
          try { rows = JSON.parse(bytes); }
          catch { res.destroy(); return; }
          if (armed && Array.isArray(rows) && rows.length === 1 && rows[0].id && rows[0].run_id) {
            armed = false;
            claimed = {id:rows[0].id, run_id:rows[0].run_id, attempts:rows[0].attempts};
            held = {res, headers:response.headers, bytes};
          } else {
            res.writeHead(response.statusCode, response.headers).end(bytes);
          }
        });
      } else {
        res.writeHead(response.statusCode, response.headers);
        response.pipe(res);
      }
    });
    pending.add(upstream);
    upstream.on("close", () => pending.delete(upstream));
    upstream.on("error", () => {
      if (!res.headersSent) res.writeHead(502).end();
      else res.destroy();
    });
    upstream.setTimeout(30000, () => upstream.destroy());
    res.on("close", () => upstream.destroy());
    req.on("aborted", () => upstream.destroy());
    req.pipe(upstream);
  });
  server.listen(0,"127.0.0.1");
  await once(server,"listening");
  return {
    origin:"http://127.0.0.1:" + server.address().port,
    fault(value) {
      assert.ok([null,"database","storage"].includes(value));
      fault = value;
    },
    rejected: kind => rejected[kind],
    arm() { assert.ok(!armed && !held); claimed = null; armed = true; },
    claim: () => claimed,
    heldAlive: () => Boolean(held && !held.res.destroyed),
    release() {
      assert.ok(held && !held.res.destroyed, "Claim was not held until release");
      held.res.writeHead(200,held.headers).end(held.bytes);
      held = null;
    },
    async close() {
      held?.res.destroy();
      for (const upstream of pending) upstream.destroy();
      const closed = new Promise((resolve,reject) => server.close(e => e ? reject(e) : resolve()));
      server.closeAllConnections();
      await closed;
    },
  };
}
