import assert from "node:assert/strict";
import { createServer } from "node:http";
import { once } from "node:events";
import { readFileSync } from "node:fs";
import { setTimeout as delay } from "node:timers/promises";
import test from "node:test";
import { createWorkerProxy } from "./r10c2-worker-proxy.mjs";
import { workload } from "./r10c2-operational.mjs";

async function mock(t) {
  let claimCount=0;
  const claim={id:"job-1",run_id:"run-1",attempts:1};
  const server=createServer((req,res)=>{
    if(req.url==="/rest/v1/rpc/lock_next_job") {
      req.resume();
      res.writeHead(200,{"content-type":"application/json"}).end(JSON.stringify(claimCount++===0?[]:[claim]));
    } else if(req.url==="/storage/v1/object/datasets-input/test") {
      res.writeHead(200).end("verified bytes");
    } else if(req.url==="/echo") {
      req.pipe(res);
    } else res.writeHead(200).end("ok");
  });
  server.listen(0,"127.0.0.1");
  await once(server,"listening");
  const p=await createWorkerProxy("http://127.0.0.1:"+server.address().port);
  t.after(async()=>{
    await p.close();
    const closed=new Promise(resolve=>server.close(resolve));
    server.closeAllConnections();
    await closed;
  });
  return {p,claim};
}
const csv=readFileSync(new URL("../../../../workers/python/tests/fixtures/syscal_sample.csv",import.meta.url));
test("capacity fixture repeats the five admitted rows without changing header or format",()=>{
  for(const rows of [5,500,5000]) {
    const [header,...lines]=workload(csv,rows).toString().trim().split("\n");
    assert.equal(header,"a,b,m,n,Rhoa,I,V");
    assert.equal(lines.length,rows);
    assert.equal(new Set(lines).size,5);
  }
  assert.throws(()=>workload(csv,5001));
});
test("fault proxy refuses any non-loopback or credential-bearing origin",async()=>{
  for(const origin of ["http://example.invalid:54321","https://127.0.0.1:54321",
    "http://user:password@127.0.0.1:54321","http://127.0.0.1:54321/base","http://127.0.0.1:54321?x=1"])
    await assert.rejects(createWorkerProxy(origin));
});
test("fault proxy forwards request bytes and normal storage responses",async t=>{
  const {p}=await mock(t);
  const echo=await fetch(p.origin+"/echo",{method:"POST",body:"payload"});
  assert.equal(await echo.text(),"payload");
  const file=await fetch(p.origin+"/storage/v1/object/datasets-input/test");
  assert.equal(await file.text(),"verified bytes");
});
test("database and storage failures are independent and reversible",async t=>{
  const {p}=await mock(t);
  p.fault("database");
  const r=await fetch(p.origin+"/rest/v1/rpc/lock_next_job",{method:"POST"});
  assert.equal(r.status,503); await r.body.cancel();
  assert.equal(p.rejected("claims"),1);
  assert.equal(await (await fetch(p.origin+"/storage/v1/object/datasets-input/test")).text(),"verified bytes");
  p.fault("storage");
  assert.equal((await fetch(p.origin+"/rest/v1/rpc/lock_next_job",{method:"POST"})).status,200);
  const s=await fetch(p.origin+"/storage/v1/object/datasets-input/test");
  assert.equal(s.status,503); await s.body.cancel();
  assert.equal(p.rejected("input"),1);
  p.fault(null);
  assert.equal(await (await fetch(p.origin+"/storage/v1/object/datasets-input/test")).text(),"verified bytes");
});
test("empty claim passes; actual committed claim is held and then released exactly once",async t=>{
  const {p,claim}=await mock(t);
  p.arm();
  const send=()=>fetch(p.origin+"/rest/v1/rpc/lock_next_job",{method:"POST",signal:AbortSignal.timeout(5000)});
  assert.deepEqual(await (await send()).json(),[]);
  assert.equal(p.claim(),null);
  let delivered=false;
  const waiting=send().then(async r=>{delivered=true; return r.json();});
  for(let i=0;i<100&&!p.claim();i++) await delay(10);
  assert.deepEqual(p.claim(),claim);
  assert.equal(delivered,false);
  p.release();
  assert.deepEqual(await waiting,[claim]);
  assert.throws(()=>p.release());
});
test("aborted claim client cannot be released as if it were still alive",async t=>{
  const {p}=await mock(t);
  p.arm();
  const url=p.origin+"/rest/v1/rpc/lock_next_job";
  await (await fetch(url,{method:"POST"})).json();
  const abort=new AbortController();
  const pending=fetch(url,{method:"POST",signal:abort.signal});
  const rejection=assert.rejects(pending);
  for(let i=0;i<100&&!p.claim();i++) await delay(10);
  assert.ok(p.claim());
  abort.abort();
  await rejection;
  // Wait for the actual loopback socket close; do not assume fixed timing.
  for(let i=0;i<100 && p.heldAlive();i++) await delay(10);
  assert.equal(p.heldAlive(),false);
  assert.throws(()=>p.release());
});
