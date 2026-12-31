// Live R09B1 gate. Called only after the R09A synthetic tenants have passed.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash, randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const sha256 = bytes => createHash("sha256").update(bytes).digest("hex");

// Migration 0005 defines normalized_uri as NOT NULL DEFAULT ''; migration
// 0009's CREATE TABLE IF NOT EXISTS does not alter that existing column.
// Migration 0010 adds a nullable normalized hash.
export function assertUnnormalizedDataset(dataset) {
  assert.ok(dataset, "Dataset row is missing");
  assert.equal(dataset.normalized_uri, "", "Unexpected normalized URI");
  assert.equal(dataset.normalized_dataset_sha256, null, "Unexpected normalized hash");
}

export async function verifyErtWorkflow({ a, b, aProject, bProject, request, ok }) {
  assert.equal(process.env.GEO_R09B_QA, "1");
  assert.equal(process.env.NEXT_PUBLIC_SUPABASE_URL, "http://127.0.0.1:54321");
  const repo = resolve("../../..");
  const fixture = readFileSync(resolve(repo, "workers/python/tests/fixtures/syscal_sample.csv"));
  const bucket = "datasets-raw";

  async function register(user, project, bytes) {
    const path = user.id + "/" + project.id + "/r09b-" + randomUUID() + ".csv";
    ok(await user.sdk.storage.from(bucket).upload(path, new Blob([bytes], {type:"text/csv"}), {
      contentType:"text/csv", upsert:false,
    }), "R09B raw fixture upload");
    return request(user, "/api/datasets", 201, {
      project_id:project.id, method:"ert", format:"csv", raw_uri:"supabase://" + bucket + "/" + path,
    });
  }
  async function details(user, runId) {
    return request(user, "/api/runs/details?run_id=" + runId, 200);
  }
  async function processQueuedRun(runId) {
    const execution = spawnSync("python", [resolve(repo, "workers/python/tests/r09b_worker_once.py"), runId], {
      cwd: repo, stdio: "inherit", timeout: 120000,
      env: {...process.env, SUPABASE_URL:"http://127.0.0.1:54321", MPLBACKEND:"Agg",
        NO_PROXY:"127.0.0.1,localhost,::1", no_proxy:"127.0.0.1,localhost,::1"},
    });
    assert.equal(execution.status, 0, "Real queue worker failed to complete fixture");
  }
  async function readSigned(user, bucket, path) {
    const signed = await request(user, "/api/storage/signed-download", 200, {bucket,path,expiresIn:60});
    const url = new URL(signed.signedUrl);
    assert.equal(url.origin, "http://127.0.0.1:54321");
    assert.ok(url.pathname.startsWith("/storage/v1/"));
    const res = await fetch(url, {redirect:"manual",signal:AbortSignal.timeout(15000)});
    assert.equal(res.status, 200);
    return Buffer.from(await res.arrayBuffer());
  }
  function config(dataset, project) {
    return {project_id:project.id, workflow_name:"ert_qc", config:{dataset_id:dataset.id, nested:{alpha:1}}};
  }

  const good = await register(a, aProject, fixture);
  const bad = await register(a, aProject, Buffer.from("not,an,ert,file\ninvalid,data\n"));
  const bDataset = await register(b, bProject, fixture);
  assertUnnormalizedDataset(bad);
  const before = (await request(a, "/api/runs", 200)).length;
  await request(a, "/api/runs", 400, {project_id:aProject.id, workflow_name:"ert_qc", config:{}});
  await request(a, "/api/runs", 400, {...config(good,aProject), dataset_id:bad.id});
  await request(a, "/api/runs", 404, config(bDataset,aProject));
  await request(a, "/api/runs", 400, config(good,bProject));
  await request(a, "/api/runs", 400, {...config(good,aProject), workflow_name:"seismic_qc"});
  await request(null, "/api/runs", 401, config(good,aProject));
  assert.equal((await request(a, "/api/runs", 200)).length, before);
  // Direct RPC must enforce ownership too, independent of the route.
  const args = {
    p_project_id:aProject.id,p_dataset_id:bDataset.id,p_workflow_name:"ert_qc",
    p_workflow_version:"ert_qc@0.1.0",p_config:{dataset_id:bDataset.id},p_config_hash:"a".repeat(64),
  };
  assert.ok((await a.sdk.rpc("enqueue_workflow_run", args)).error);
  assert.equal((await request(a,"/api/runs",200)).length,before);
  console.log("PASS R09B invalid enqueue and cross-tenant RPC rejected without run creation");

  // Legacy config.dataset_id is accepted and copied into authoritative run and job fields.
  const enqueued = await request(a, "/api/runs", 201, config(good,aProject));
  const id = enqueued.run.id;
  assert.equal(enqueued.run.dataset_id, good.id);
  assert.equal(enqueued.run.project_id, aProject.id);
  assert.equal(enqueued.run.status,"queued");
  assert.match(enqueued.run.config_hash,/^[a-f0-9]{64}$/);
  const queued = await details(a,id);
  assert.equal(queued.jobs.length,1);
  assert.equal(queued.jobs[0].id,enqueued.job_id);
  assert.equal(queued.jobs[0].payload.dataset_id,good.id);
  assert.equal(queued.jobs[0].payload.workflow_version,"ert_qc@0.1.0");
  assert.equal(queued.jobs[0].status,"queued");
  await request(b, "/api/runs/details?run_id=" + id, 404);
  console.log("PASS R09B atomic queue creation and dataset linkage");

  await processQueuedRun(id);
  const done = await details(a,id);
  assert.equal(done.run.status,"succeeded", "Run did not succeed");
  assert.equal(done.jobs[0].status,"succeeded","Job did not succeed");
  assert.equal(done.jobs[0].attempts,1);
  assert.ok(done.run.started_at && done.run.finished_at && done.run.worker_version);
  const datasets = await request(a,"/api/datasets",200);
  const normalized = datasets.find(d => d.id === good.id);
  assert.equal(normalized.raw_dataset_sha256,sha256(fixture));
  assert.match(normalized.normalized_uri,/^supabase:\/\/datasets-norm\//);
  const normalizedPath = normalized.normalized_uri.slice("supabase://datasets-norm/".length);
  const canonicalBytes = await readSigned(a,"datasets-norm",normalizedPath);
  assert.equal(sha256(canonicalBytes),normalized.normalized_dataset_sha256);
  const canonical = JSON.parse(canonicalBytes);
  assert.equal(canonical.measurements.length,5);
  assert.deepEqual(canonical.measurements.map(m=>m.apparent_resistivity),[12.5,15.2,18.7,20.1,22.3]);
  console.log("PASS R09B real worker ingestion and normalized bytes/hash integrity");

  const summaries = done.artifacts.filter(x=>x.type==="qc_summary");
  assert.equal(summaries.length,1);
  const summary = summaries[0];
  const summaryBytes = await readSigned(a,"artifacts",summary.path);
  assert.equal(sha256(summaryBytes),summary.content_sha256);
  const qc = JSON.parse(summaryBytes);
  assert.equal(qc.metrics.measurement_count,5);
  assert.equal(qc.metrics.valid_resistivity_count,5);
  assert.ok(Math.abs(qc.metrics.resistivity_stats.mean-17.76)<1e-6);
  assert.equal(qc.provenance.raw_sha256,sha256(fixture));
  assert.equal(qc.provenance.normalized_sha256,normalized.normalized_dataset_sha256);
  assert.equal(qc.provenance.config_hash,done.run.config_hash);
  assert.equal(summary.metadata.dataset_id, good.id);
  const plots = done.artifacts.filter(x=>x.type==="qc_plot");
  assert.equal(plots.length,3);
  for (const plot of plots) {
    const bytes=await readSigned(a,"artifacts",plot.path);
    assert.equal(sha256(bytes),plot.content_sha256);
    assert.ok(bytes.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10])));
  }
  await request(b,"/api/storage/signed-download",400,{bucket:"artifacts",path:summary.path});
  await request(b,"/api/storage/signed-download",400,{bucket:"datasets-norm",path:normalizedPath});
  console.log("PASS R09B QC metrics, provenance, three PNGs, and generated-output tenant isolation");

  // New top-level dataset ID path; malformed data must not produce success.
  const failed = await request(a,"/api/runs",201,{
    project_id:aProject.id,dataset_id:bad.id,workflow_name:"ert_qc",config:{},
  });
  await processQueuedRun(failed.run.id);
  const failure = await details(a,failed.run.id);
  assert.equal(failure.run.status,"failed");
  assert.equal(failure.jobs[0].status,"failed");
  assert.match(failure.jobs[0].last_error,/Parsing failed:/);
  assert.equal(failure.artifacts.length,0);
  const badAfter=(await request(a,"/api/datasets",200)).find(d=>d.id===bad.id);
  assertUnnormalizedDataset(badAfter);
  console.log("PASS R09B malformed file fails explicitly without false QC success");

  // A legacy direct PostgREST client can still create a dataset row. Prove the
  // privileged worker refuses another tenant's object even if the web API was bypassed.
  const forged = ok(await a.sdk.from("datasets").insert({
    project_id:aProject.id, method:"ert", format:"csv", raw_uri:bDataset.raw_uri,
  }).select("id").single(), "Create synthetic invalid raw reference");
  const forgedRun = await request(a,"/api/runs",201,{
    project_id:aProject.id,dataset_id:forged.id,workflow_name:"ert_qc",config:{},
  });
  await processQueuedRun(forgedRun.run.id);
  const denied = await details(a,forgedRun.run.id);
  assert.equal(denied.run.status,"failed");
  assert.equal(denied.jobs[0].status,"failed");
  assert.match(denied.jobs[0].last_error,/outside the run owner scope/);
  assert.equal(denied.artifacts.length,0);
  const forgedAfter=(await request(a,"/api/datasets",200)).find(d=>d.id===forged.id);
  assertUnnormalizedDataset(forgedAfter);
  console.log("PASS R09B privileged worker rejects forged cross-tenant Storage reference");

  console.log("R09B.1 live integration groups passed: 6");
}
