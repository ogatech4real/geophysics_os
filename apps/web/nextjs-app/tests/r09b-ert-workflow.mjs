// Live R09B1 gate. Called only after the R09A synthetic tenants have passed.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash, randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { setTimeout as delay } from "node:timers/promises";

const sha256 = bytes => createHash("sha256").update(bytes).digest("hex");

// Migration 0005 defines normalized_uri as NOT NULL DEFAULT ''; migration
// 0009's CREATE TABLE IF NOT EXISTS does not alter that existing column.
// Migration 0010 adds a nullable normalized hash.
export function assertUnnormalizedDataset(dataset) {
  assert.ok(dataset, "Dataset row is missing");
  assert.equal(dataset.normalized_uri, "", "Unexpected normalized URI");
  assert.equal(dataset.normalized_dataset_sha256, null, "Unexpected normalized hash");
}

export async function verifyErtWorkflow({ a, b, aProject, bProject, request, ok, admin }) {
  assert.equal(process.env.GEO_R09B_QA, "1");
  assert.equal(process.env.NEXT_PUBLIC_SUPABASE_URL, "http://127.0.0.1:54321");
  const repo = resolve("../../..");
  const fixture = readFileSync(resolve(repo, "workers/python/tests/fixtures/syscal_sample.csv"));
  const bucket = "datasets-raw";

  async function register(user, project, bytes, format = "csv") {
    const native = format === "ert-observation-package/v1";
    const contentType = native ? "application/json" : "text/csv";
    const path = user.id + "/" + project.id + "/r09b-" + randomUUID() + (native ? ".json" : ".csv");
    ok(await user.sdk.storage.from(bucket).upload(path, new Blob([bytes], {type:contentType}), {
      contentType, upsert:false,
    }), "R09B raw fixture upload");
    return request(user, "/api/datasets", 201, {
      project_id:project.id, method:"ert", format, raw_uri:"supabase://" + bucket + "/" + path,
    });
  }
  async function details(user, runId) {
    return request(user, "/api/runs/details?run_id=" + runId, 200);
  }
  let releaseImageRuns = 0;
  async function processUsingReleaseImage(runId, attempt) {
    const image = process.env.GEO_R10A_WORKER_IMAGE;
    assert.equal(image, "geophos-worker:" + process.env.GITHUB_SHA);
    const name = "geophos-r10a-" + randomUUID();
    const env = {...process.env, SUPABASE_URL:"http://127.0.0.1:54321"};
    try {
      const launch = spawnSync("docker", ["run","-d","--network","host","--name",name,
        "--memory=512m","--memory-swap=512m","--cpus=1",
        "--cap-drop=ALL","--security-opt=no-new-privileges=true",
        "--read-only","--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777",
        "-e","SUPABASE_URL","-e","SUPABASE_SERVICE_ROLE_KEY","-e","WORKER_ID",
        "-e","HEALTH_PORT=18081","-e","OPENAI_API_KEY=",image],
        {env, encoding:"utf8", timeout:30000});
      assert.equal(launch.status, 0, "Release worker image could not start");
      let result;
      let ready = false;
      const deadline = Date.now() + 120000;
      while (Date.now() < deadline) {
        try {
          const health = await fetch("http://127.0.0.1:18081/ready", {signal:AbortSignal.timeout(2000)});
          ready = health.status === 200;
          await health.body?.cancel();
        } catch {}
        result = await details(a,runId);
        if (result.run.status === "failed") throw new Error("Release worker job failed");
        if (ready && result.run.status === "succeeded") break;
        await delay(1000);
      }
      assert.ok(ready, "Real worker dependency readiness did not pass");
      assert.equal(result?.run.status, "succeeded", "Release worker did not process the real queue");
      assert.equal(result.jobs[0].attempts, attempt);
      assert.equal(result.run.worker_version, process.env.GITHUB_SHA);
      assert.equal(result.run.engine_version, process.env.GITHUB_SHA);
      releaseImageRuns++;
      console.log("PASS R10A running release image consumed real queued job, attempt", attempt);
    } finally {
      spawnSync("docker", ["rm","-f",name], {stdio:"ignore",timeout:30000});
    }
  }
  async function processQueuedRun(runId, attempt = 1) {
    // First successful QC and retry/reclaimed-lease fixtures execute the built,
    // normally polling image. Other detailed cases keep their existing one-shot harness.
    if (process.env.GEO_R10A_WORKER_IMAGE && (releaseImageRuns === 0 || attempt === 2)) {
      return processUsingReleaseImage(runId, attempt);
    }
    const execution = spawnSync("python", [resolve(repo, "workers/python/tests/r09b_worker_once.py"), runId, String(attempt)], {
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
  const input = good.input_revision;
  assert.equal(input.dataset_id,good.id);
  assert.equal(input.raw_sha256,sha256(fixture));
  assert.equal(input.size_bytes,fixture.length);
  assert.equal(input.source_uri,good.raw_uri);
  assert.equal(input.registration_version,"ert-input/v1");
  const inputPath = input.snapshot_uri.slice("supabase://datasets-input/".length);
  assert.ok((await readSigned(a,"datasets-input",inputPath)).equals(fixture));
  assert.deepEqual(ok(await b.sdk.from("dataset_input_revisions").select("*").eq("dataset_id",good.id),
    "Foreign input revision RLS"),[]);
  assert.ok((await b.sdk.storage.from("datasets-input").download(inputPath)).error);
  assert.ok((await a.sdk.storage.from("datasets-input").upload(inputPath,new Blob(["tampered"]),
    {contentType:"application/octet-stream",upsert:true})).error);
  await a.sdk.storage.from("datasets-input").remove([inputPath]);
  assert.ok((await readSigned(a,"datasets-input",inputPath)).equals(fixture));
  await request(b,"/api/storage/signed-download",400,{bucket:"datasets-input",path:inputPath});
  await request(a,"/api/storage/signed-upload",403,{bucket:"datasets-input",path:inputPath,contentType:"application/octet-stream"});
  await request(a,"/api/datasets",404,{project_id:aProject.id,method:"ert",format:"csv",
    raw_uri:"supabase://datasets-raw/"+a.id+"/"+randomUUID()+".csv"});
  console.log("PASS R09C.0B2 verified snapshot, tenant isolation, immutable browser access and missing source rejection");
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
  assert.equal(enqueued.run.input_revision_id, good.id);
  assert.equal(enqueued.run.project_id, aProject.id);
  assert.equal(enqueued.run.status,"queued");
  assert.match(enqueued.run.config_hash,/^[a-f0-9]{64}$/);
  const queued = await details(a,id);
  assert.equal(queued.dataset_revision,null);
  assert.deepEqual(queued.input_revision,input);
  assert.equal(queued.jobs.length,1);
  assert.equal(queued.jobs[0].id,enqueued.job_id);
  assert.equal(queued.jobs[0].payload.dataset_id,good.id);
  assert.equal(queued.jobs[0].payload.workflow_version,"ert_qc@0.1.0");
  assert.equal(queued.jobs[0].status,"queued");
  await request(b, "/api/runs/details?run_id=" + id, 404);
  console.log("PASS R09B atomic queue creation and dataset linkage");

  // Original source replacement after queue creation must not alter the run.
  const mutablePath = good.raw_uri.slice("supabase://datasets-raw/".length);
  ok(await a.sdk.storage.from("datasets-raw").upload(mutablePath,new Blob(["replacement,not,original\n"]),
    {contentType:"text/csv",upsert:true}),"Replace mutable source after enqueue");
  assert.notEqual(sha256(await readSigned(a,"datasets-raw",mutablePath)),input.raw_sha256);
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
  assert.equal(qc.scientific_readiness.status,"qc_only");
  assert.equal(qc.scientific_readiness.required_observation_schema,"ert-observations/v1");
  assert.equal(qc.scientific_readiness.observation_contract_qualified,false);
  assert.equal(qc.scientific_readiness.field_inversion_qualified,false);
  assert.deepEqual(summary.metadata.scientific_readiness,qc.scientific_readiness);
  assert.equal(qc.metrics.measurement_count,5);
  assert.equal(qc.metrics.valid_resistivity_count,5);
  assert.ok(Math.abs(qc.metrics.resistivity_stats.mean-17.76)<1e-6);
  assert.equal(qc.provenance.raw_sha256,sha256(fixture));
  assert.equal(qc.provenance.input_revision_id,good.id);
  assert.equal(qc.provenance.input_snapshot_uri,input.snapshot_uri);
  assert.equal(qc.provenance.parser_contract_version,"ert-ingestion/v1");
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

  // R09C.0B1: normalized output belongs to its own successful run, not to
  // the mutable latest-publication pointer on the logical dataset.
  const firstRevision = done.dataset_revision;
  assert.ok(firstRevision, "Successful ERT run did not publish a QC revision");
  assert.equal(firstRevision.run_id,id);
  assert.equal(firstRevision.dataset_id,good.id);
  assert.equal(firstRevision.input_revision_id,good.id);
  assert.equal(firstRevision.project_id,aProject.id);
  assert.equal(firstRevision.created_by,a.id);
  assert.equal(firstRevision.workspace_id,good.workspace_id);
  assert.equal(firstRevision.attempt,1);
  assert.equal(firstRevision.normalized_uri,normalized.normalized_uri);
  assert.equal(firstRevision.raw_dataset_sha256,sha256(fixture));
  assert.equal(firstRevision.normalized_dataset_sha256,sha256(canonicalBytes));
  assert.equal(firstRevision.qc_summary_sha256,summary.content_sha256);
  assert.equal(firstRevision.config_hash,done.run.config_hash);
  assert.equal(firstRevision.workflow_version,done.run.workflow_version);
  assert.equal(firstRevision.worker_version,done.run.worker_version);
  assert.equal(firstRevision.engine_version,done.run.engine_version);
  assert.ok(firstRevision.published_at);
  assert.deepEqual(ok(await a.sdk.from("dataset_qc_revisions").select("*")
    .eq("run_id",id).single(),"Read own revision"),firstRevision);
  assert.deepEqual(ok(await b.sdk.from("dataset_qc_revisions").select("*")
    .eq("run_id",id),"Foreign revision RLS"),[]);
  assert.ok((await a.sdk.from("dataset_qc_revisions").update({worker_version:"forged"})
    .eq("run_id",id)).error, "Browser modified immutable revision");
  assert.ok((await a.sdk.from("dataset_qc_revisions").insert({...firstRevision,run_id:randomUUID()})).error,
    "Browser inserted immutable revision");

  const repeat = await request(a,"/api/runs",201,config(good,aProject));
  await processQueuedRun(repeat.run.id);
  const repeated = await details(a,repeat.run.id);
  assert.equal(repeated.run.status,"succeeded");
  const newRevision = repeated.dataset_revision;
  assert.equal(newRevision.run_id,repeat.run.id);
  assert.equal(newRevision.dataset_id,good.id);
  assert.equal(newRevision.raw_dataset_sha256,firstRevision.raw_dataset_sha256);
  assert.equal(newRevision.normalized_dataset_sha256,firstRevision.normalized_dataset_sha256);
  assert.notEqual(newRevision.normalized_uri,firstRevision.normalized_uri);
  assert.deepEqual((await details(a,id)).dataset_revision,firstRevision);
  const latest = (await request(a,"/api/datasets",200)).find(d=>d.id===good.id);
  assert.equal(latest.normalized_uri,newRevision.normalized_uri);
  const both = ok(await a.sdk.from("dataset_qc_revisions").select("run_id,normalized_uri")
    .eq("dataset_id",good.id),"List retained dataset revisions");
  assert.equal(both.length,2);
  assert.deepEqual(new Set(both.map(row=>row.run_id)),new Set([id,repeat.run.id]));
  assert.ok((await readSigned(a,"datasets-norm",normalizedPath)).equals(canonicalBytes));
  const oldDirect = ok(await a.sdk.storage.from("datasets-norm").download(normalizedPath),
    "Read historical normalized object through Storage SDK");
  assert.ok(Buffer.from(await oldDirect.arrayBuffer()).equals(canonicalBytes));
  const newerPath = newRevision.normalized_uri.slice("supabase://datasets-norm/".length);
  assert.equal(sha256(await readSigned(a,"datasets-norm",newerPath)),newRevision.normalized_dataset_sha256);
  await request(b,"/api/storage/signed-download",400,{bucket:"datasets-norm",path:normalizedPath});
  assert.ok((await b.sdk.storage.from("datasets-norm").createSignedUrl(normalizedPath,60)).error);
  console.log("PASS R09C.0B1 two committed QC revisions, historical byte access, direct tenant RLS and write denial");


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
  assert.equal(failure.dataset_revision,null);
  const badAfter=(await request(a,"/api/datasets",200)).find(d=>d.id===bad.id);
  assertUnnormalizedDataset(badAfter);
  console.log("PASS R09B malformed file fails explicitly without false QC success");

  // A legacy direct PostgREST client can still create a dataset row. Prove the
  // privileged worker refuses another tenant's object even if the web API was bypassed.
  const forged = ok(await a.sdk.from("datasets").insert({
    project_id:aProject.id, method:"ert", format:"csv", raw_uri:bDataset.raw_uri,
  }).select("id").single(), "Create synthetic invalid raw reference");
  await request(a,"/api/runs",400,{
    project_id:aProject.id,dataset_id:forged.id,workflow_name:"ert_qc",config:{},
  });
  // Legacy direct row creation remains allowed but it cannot execute ERT QC.
  const forgedRun = ok(await a.sdk.from("runs").insert({
    project_id:aProject.id,dataset_id:forged.id,workflow_name:"ert_qc",
    workflow_version:"ert_qc@0.1.0",config:{dataset_id:forged.id},config_hash:"a".repeat(64),status:"queued",
  }).select("id,input_revision_id").single(),"Legacy forged run fixture");
  assert.equal(forgedRun.input_revision_id,null);
  ok(await a.sdk.from("jobs").insert({run_id:forgedRun.id,kind:"workflow",status:"queued",
    payload:{workflow_name:"ert_qc",dataset_id:forged.id}}),"Legacy forged job fixture");
  await processQueuedRun(forgedRun.id);
  const denied = await details(a,forgedRun.id);
  assert.equal(denied.run.status,"failed");
  assert.equal(denied.jobs[0].status,"failed");
  assert.match(denied.jobs[0].last_error,/requires a verified input revision/);
  assert.equal(denied.artifacts.length,0);
  assert.equal(denied.dataset_revision,null);
  const forgedAfter=(await request(a,"/api/datasets",200)).find(d=>d.id===forged.id);
  assertUnnormalizedDataset(forgedAfter);
  console.log("PASS R09B privileged worker rejects forged cross-tenant Storage reference");

  // A privileged Storage administrator can damage physical bytes. Confirm
  // that this is detected, rather than silently generating a new QC result.
  for (const mode of ["corrupt","missing"]) {
    const damaged = await register(a,aProject,fixture);
    const queuedDamage = await request(a,"/api/runs",201,config(damaged,aProject));
    const path = damaged.input_revision.snapshot_uri.slice("supabase://datasets-input/".length);
    if (mode === "corrupt") {
      ok(await admin.storage.from("datasets-input").upload(path,new Blob(["corrupt snapshot"]),
        {contentType:"application/octet-stream",upsert:true}),"Corrupt isolated input fixture");
    } else {
      ok(await admin.storage.from("datasets-input").remove([path]),"Remove isolated input fixture");
    }
    await processQueuedRun(queuedDamage.run.id);
    const stopped = await details(a,queuedDamage.run.id);
    assert.equal(stopped.run.status,"failed");
    assert.equal(stopped.jobs[0].status,"failed");
    assert.match(stopped.jobs[0].last_error, mode === "corrupt" ? /hash or size mismatch/ : /Storage download failed/);
    assert.equal(stopped.artifacts.length,0);
    assert.equal(stopped.dataset_revision,null);
    assertUnnormalizedDataset((await request(a,"/api/datasets",200)).find(d=>d.id===damaged.id));
  }
  console.log("PASS R09C.0B2 changed source does not change pinned processing; corrupted/missing snapshot fails closed");

  console.log("R09B.1 live integration groups passed: 6");

  // Competing real HTTP claims; a synthetic transient failure is finalized via
  // the service-only RPC, then the actual Python worker processes attempt 2.
  // The parent harness has already asserted the isolated local stack.
  const retryDataset = await register(a, aProject, fixture);
  const retryRun = await request(a, "/api/runs", 201, config(retryDataset, aProject));
  const contenders = ["r09b2a-a", "r09b2a-b"];
  const claims = await Promise.all(contenders.map(worker_id =>
    admin.rpc("lock_next_job", {worker_id})
  ));
  const winners = claims.flatMap((result, i) =>
    ok(result, "Competing queue claim").map(row => ({row, worker_id:contenders[i]}))
  );
  assert.equal(winners.length, 1, "Exactly one worker must claim the queued run");
  const {row, worker_id} = winners[0];
  assert.equal(row.run_id, retryRun.run.id);
  assert.equal(row.attempts, 1);
  const running = await details(a, retryRun.run.id);
  assert.equal(running.run.status, "running");
  assert.equal(running.jobs[0].status, "running");
  assert.equal(running.jobs[0].locked_by, worker_id);
  assert.ok(running.run.started_at && running.jobs[0].locked_at);
  const transition = {
    p_job_id:row.id, p_worker_id:worker_id, p_attempt:1, p_status:"queued",
    p_last_error:"R09B2A synthetic transient failure",
    p_next_run_at:new Date(Date.now()+60000).toISOString(),
    p_worker_version:"r09b2a-test", p_engine_version:"r09b2a-test",
  };
  assert.ok((await a.sdk.rpc("finish_workflow_job", transition)).error);
  assert.equal(ok(await admin.rpc("finish_workflow_job", transition), "Requeue"), true);
  assert.equal(ok(await admin.rpc("finish_workflow_job", transition), "Requeue replay"), true);
  const delayed = await details(a, retryRun.run.id);
  assert.equal(delayed.run.status, "queued");
  assert.equal(delayed.jobs[0].status, "queued");
  assert.equal(delayed.jobs[0].locked_by, null);
  assert.equal(delayed.jobs[0].locked_at, null);
  assert.equal(delayed.artifacts.length, 0);
  assert.ok(Date.parse(delayed.jobs[0].next_run_at)>Date.now());
  assert.deepEqual(ok(await admin.rpc("lock_next_job", {worker_id:"r09b2a-early"}), "Early claim"), []);
  // Accelerate only this synthetic test job instead of sleeping one minute.
  ok(await admin.from("jobs").update({next_run_at:new Date(Date.now()-1000).toISOString()})
    .eq("id",row.id).select("id").single(), "Make synthetic retry due");
  await processQueuedRun(retryRun.run.id, 2);
  const retried = await details(a, retryRun.run.id);
  assert.equal(retried.run.status, "succeeded");
  assert.equal(retried.jobs[0].status, "succeeded");
  assert.equal(retried.jobs[0].attempts, 2);
  assert.equal(retried.jobs[0].locked_by, null);
  assert.equal(retried.jobs[0].locked_at, null);
  assert.equal(retried.jobs[0].next_run_at, null);
  assert.equal(retried.jobs[0].last_error, null);
  assert.equal(retried.run.started_at, running.run.started_at);
  assert.ok(retried.run.finished_at);
  assert.equal(retried.artifacts.length, 4);
  assert.equal(retried.artifacts.filter(x=>x.type==="qc_summary").length, 1);
  assert.equal(retried.artifacts.filter(x=>x.type==="qc_plot").length, 3);
  assert.equal(ok(await admin.rpc("finish_workflow_job", transition), "Stale retry"), false);
  for (const completed of [done, failure, denied]) {
    assert.equal(completed.jobs[0].locked_by, null);
    assert.equal(completed.jobs[0].locked_at, null);
    assert.equal(completed.jobs[0].next_run_at, null);
  }
  console.log("PASS R09B.2A competing HTTP claims, delayed retry, stale rejection and real worker completion");

  // Simulate a process disappearing after staging a real object, with no
  // publication RPC. Only the disposable CI fixture's clock is accelerated.
  const crashDataset = await register(a,aProject,fixture);
  const crashRun = await request(a,"/api/runs",201,config(crashDataset,aProject));
  const crashed = ok(await admin.rpc("lock_next_job",{worker_id:"r09b2b-crashed"}),"Crash claim")[0];
  assert.equal(crashed.run_id,crashRun.run.id);
  const leaseArgs = {p_job_id:crashed.id,p_worker_id:"r09b2b-crashed",p_attempt:1};
  assert.ok((await a.sdk.rpc("renew_workflow_lease",leaseArgs)).error);
  assert.equal(ok(await admin.rpc("renew_workflow_lease",leaseArgs),"Renew lease"),true);
  const staged = Buffer.from('{"abandoned":true}');
  const abandonedPath = a.id+"/"+crashRun.run.id+"/attempt-1/"+sha256(staged)+"/summary.json";
  ok(await admin.storage.from("artifacts").upload(abandonedPath,new Blob([staged],{type:"application/json"}),
    {contentType:"application/json",upsert:false}),"Stage abandoned object");
  await request(a,"/api/storage/signed-download",404,{bucket:"artifacts",path:abandonedPath});
  const abandonedNormPath = a.id+"/"+crashDataset.id+"/"+crashRun.run.id+"/attempt-1/"+sha256(staged)+"/normalized.json";
  ok(await admin.storage.from("datasets-norm").upload(abandonedNormPath,new Blob([staged],{type:"application/json"}),
    {contentType:"application/json",upsert:false}),"Stage abandoned normalized object");
  await request(a,"/api/storage/signed-download",404,{bucket:"datasets-norm",path:abandonedNormPath});
  assert.ok((await a.sdk.storage.from("datasets-norm").createSignedUrl(abandonedNormPath,60)).error);
  assert.ok((await a.sdk.storage.from("artifacts").createSignedUrl(abandonedPath,60)).error);
  ok(await admin.from("jobs").update({lease_expires_at:new Date(Date.now()-1000).toISOString()})
    .eq("id",crashed.id).select("id").single(),"Expire synthetic lease");
  assert.equal(ok(await admin.rpc("renew_workflow_lease",leaseArgs),"Expired renewal"),false);
  assert.deepEqual(ok(await admin.rpc("lock_next_job",{worker_id:"r09b2b-sweeper"}),"Recover expired lease"),[]);
  const recovered = await details(a,crashRun.run.id);
  assert.equal(recovered.run.status,"queued");
  assert.equal(recovered.jobs[0].status,"queued");
  assert.equal(recovered.jobs[0].attempts,1);
  assert.equal(recovered.jobs[0].lease_expires_at,null);
  assert.equal(recovered.artifacts.length,0);
  assert.match(recovered.jobs[0].last_error,/lease expired/);
  assertUnnormalizedDataset((await request(a,"/api/datasets",200)).find(d=>d.id===crashDataset.id));
  ok(await admin.from("jobs").update({next_run_at:new Date(Date.now()-1000).toISOString()})
    .eq("id",crashed.id).select("id").single(),"Make expired job due");
  await processQueuedRun(crashRun.run.id,2);
  const recoveredDone = await details(a,crashRun.run.id);
  assert.equal(recoveredDone.run.status,"succeeded");
  const completedJob = recoveredDone.jobs[0];
  assert.equal(completedJob.status,"succeeded");
  assert.equal(completedJob.attempts,2);
  assert.equal(completedJob.lease_expires_at,null);
  assert.equal(recoveredDone.artifacts.length,4);
  for (const artifact of recoveredDone.artifacts) {
    assert.ok(artifact.path.includes("/attempt-2/"));
    assert.equal(artifact.metadata.attempt,2);
    assert.equal(sha256(await readSigned(a,"artifacts",artifact.path)),artifact.content_sha256);
  }
  const recoveredDataset=(await request(a,"/api/datasets",200)).find(d=>d.id===crashDataset.id);
  assert.ok(recoveredDataset.normalized_uri.includes("/attempt-2/"));
  const recoveredNormPath=recoveredDataset.normalized_uri.slice("supabase://datasets-norm/".length);
  assert.equal(sha256(await readSigned(a,"datasets-norm",recoveredNormPath)),recoveredDataset.normalized_dataset_sha256);
  await request(a,"/api/storage/signed-download",404,{bucket:"artifacts",path:abandonedPath});
  assert.ok((await a.sdk.storage.from("artifacts").createSignedUrl(abandonedPath,60)).error);
  const replay = {p_job_id:crashed.id,p_worker_id:completedJob.completion_worker_id,p_attempt:2,
    p_artifacts:completedJob.completion_manifest.artifacts,p_dataset:completedJob.completion_manifest.dataset,
    p_worker_version:recoveredDone.run.worker_version,p_engine_version:recoveredDone.run.engine_version};
  assert.ok((await a.sdk.rpc("publish_workflow_outputs",replay)).error);
  assert.equal(ok(await admin.rpc("publish_workflow_outputs",replay),"Identical publish replay"),true);
  assert.equal(ok(await admin.rpc("publish_workflow_outputs",{...replay,p_worker_id:"r09b2b-crashed",p_attempt:1}),
    "Stale attempt publication"),false);
  assert.equal(ok(await admin.rpc("publish_workflow_outputs",{...replay,p_dataset:{...replay.p_dataset,extra:true}}),
    "Changed manifest replay"),false);
  assert.equal((await details(a,crashRun.run.id)).artifacts.length,4);
  const finalRevision = (await details(a,crashRun.run.id)).dataset_revision;
  assert.equal(finalRevision.attempt,2);
  assert.equal(finalRevision.normalized_uri,recoveredDataset.normalized_uri);
  assert.deepEqual(ok(await a.sdk.from("dataset_qc_revisions").select("run_id")
    .eq("run_id",crashRun.run.id),"Exact revision replay"),[{run_id:crashRun.run.id}]);
  await request(a,"/api/storage/signed-download",404,{bucket:"datasets-norm",path:abandonedNormPath});
  assert.ok((await a.sdk.storage.from("datasets-norm").createSignedUrl(abandonedNormPath,60)).error);
  console.log("PASS R09B.2B expired-lease recovery, abandoned object isolation, real attempt-2 output hashes and exact publication replay");

  // R09C.1B: a native, explicitly declared package traverses the same verified
  // registration/queue/leased publication path, without the legacy parser.
  const nativeFormat = "ert-observation-package/v1";
  const nativeBytes = readFileSync(resolve(repo,
    "apps/web/nextjs-app/public/examples/ert-observation-package-v1.json"));
  const nativeDocument = JSON.parse(nativeBytes);
  const native = await register(a, aProject, nativeBytes, nativeFormat);
  assertUnnormalizedDataset(native);
  assert.equal(native.input_revision.format,nativeFormat);
  assert.equal(native.input_revision.raw_sha256,sha256(nativeBytes));
  const nativeInputPath = native.input_revision.snapshot_uri.slice("supabase://datasets-input/".length);
  assert.ok((await readSigned(a,"datasets-input",nativeInputPath)).equals(nativeBytes));
  await request(b,"/api/storage/signed-download",400,{bucket:"datasets-input",path:nativeInputPath});
  assert.ok((await a.sdk.from("dataset_input_revisions").update({format:"csv"})
    .eq("dataset_id",native.id)).error);
  await request(a,"/api/datasets",400,{project_id:aProject.id,method:"ert_ip",format:nativeFormat,raw_uri:native.raw_uri});
  await request(a,"/api/datasets",400,{project_id:aProject.id,method:"ert",format:"ert-observation-package/v2",raw_uri:native.raw_uri});
  await request(a,"/api/datasets",400,{project_id:aProject.id,method:"ert",format:nativeFormat,raw_uri:good.raw_uri});
  const nativeRun = await request(a,"/api/runs",201,{...config(native,aProject),
    config:{dataset_id:native.id,format:"csv"}});
  assert.equal(nativeRun.run.input_revision_id,native.id);
  assert.equal((await details(a,nativeRun.run.id)).dataset_revision,null);
  // The worker must select the immutable format and pinned bytes, not job
  // config, source filename heuristics, latest dataset or replaced raw upload.
  const nativeMutablePath = native.raw_uri.slice("supabase://datasets-raw/".length);
  ok(await a.sdk.storage.from("datasets-raw").upload(nativeMutablePath,new Blob(["{}"],{type:"application/json"}),
    {contentType:"application/json",upsert:true}),"Replace native mutable upload");
  await processQueuedRun(nativeRun.run.id);
  const nativeDone = await details(a,nativeRun.run.id);
  assert.equal(nativeDone.run.status,"succeeded");
  assert.equal(nativeDone.jobs[0].status,"succeeded");
  assert.equal(nativeDone.artifacts.length,1);
  const nativeRevision = nativeDone.dataset_revision;
  assert.equal(nativeRevision.input_revision_id,native.id);
  assert.equal(nativeRevision.raw_dataset_sha256,sha256(nativeBytes));
  const nativeNormPath = nativeRevision.normalized_uri.slice("supabase://datasets-norm/".length);
  const nativeNormalized = await readSigned(a,"datasets-norm",nativeNormPath);
  assert.equal(sha256(nativeNormalized),nativeRevision.normalized_dataset_sha256);
  assert.deepEqual(JSON.parse(nativeNormalized),nativeDocument);
  const nativeSummary = nativeDone.artifacts[0];
  assert.equal(nativeSummary.type,"qc_summary");
  assert.equal(nativeSummary.content_sha256,nativeRevision.qc_summary_sha256);
  const nativeSummaryBytes = await readSigned(a,"artifacts",nativeSummary.path);
  assert.equal(sha256(nativeSummaryBytes),nativeSummary.content_sha256);
  const nativeQC = JSON.parse(nativeSummaryBytes);
  assert.equal(nativeQC.scientific_readiness.status,"observation_contract_admitted");
  assert.equal(nativeQC.scientific_readiness.observation_contract_qualified,true);
  assert.equal(nativeQC.scientific_readiness.field_inversion_qualified,false);
  assert.equal(nativeQC.scientific_readiness.acquisition_provenance_verified,false);
  assert.equal(nativeQC.scientific_readiness.declared_data_origin,"synthetic");
  assert.equal(nativeQC.scientific_readiness.declared_uncertainty_method,"synthetic_model");
  assert.deepEqual(nativeSummary.metadata.scientific_readiness,nativeQC.scientific_readiness);
  assert.equal(nativeQC.metrics.measurement_count,5);
  assert.equal(nativeQC.metrics.unique_ordered_abmn_count,4);
  assert.ok(Math.abs(nativeQC.metrics.resistivity_stats.min-100)<1e-9);
  assert.ok(Math.abs(nativeQC.metrics.resistivity_stats.max-100)<1e-9);
  assert.equal(nativeQC.provenance.normalized_sha256,nativeRevision.normalized_dataset_sha256);
  assert.equal(nativeQC.provenance.input_revision_id,native.id);
  await request(b,"/api/storage/signed-download",400,{bucket:"datasets-norm",path:nativeNormPath});
  await request(b,"/api/storage/signed-download",400,{bucket:"artifacts",path:nativeSummary.path});
  await request(b,"/api/runs/details?run_id="+nativeRun.run.id,404);

  const nativeAgain = await request(a,"/api/runs",201,config(native,aProject));
  await processQueuedRun(nativeAgain.run.id);
  const subsequentNative = await details(a,nativeAgain.run.id);
  assert.equal(subsequentNative.run.status,"succeeded");
  assert.notEqual(subsequentNative.dataset_revision.normalized_uri,nativeRevision.normalized_uri);
  assert.equal(subsequentNative.dataset_revision.normalized_dataset_sha256,nativeRevision.normalized_dataset_sha256);
  assert.deepEqual((await details(a,nativeRun.run.id)).dataset_revision,nativeRevision);
  assert.ok((await readSigned(a,"datasets-norm",nativeNormPath)).equals(nativeNormalized));
  // Export must follow the original publication even after the dataset's
  // compatibility pointer has advanced to a subsequent run.
  const originalExport=await request(a,"/api/runs/export-manifest?run_id="+nativeRun.run.id,200);
  const nextExport=await request(a,"/api/runs/export-manifest?run_id="+nativeAgain.run.id,200);
  assert.equal(originalExport.manifest.input_format,nativeFormat);
  assert.equal(originalExport.manifest.files.find(f=>f.role==="raw_input").name,"input/raw.json");
  assert.equal(originalExport.manifest.files.find(f=>f.role==="normalized_dataset").sha256,nativeRevision.normalized_dataset_sha256);
  assert.equal(originalExport.locations.find(f=>f.bucket==="datasets-norm").path,nativeNormPath);
  assert.notEqual(originalExport.locations.find(f=>f.bucket==="datasets-norm").path,nextExport.locations.find(f=>f.bucket==="datasets-norm").path);
  await request(b,"/api/runs/export-manifest?run_id="+nativeRun.run.id,404);
  console.log("PASS R09C.1B native package admission, immutable signed values/uncertainty/provenance, tenant isolation and reproducible revisions");

  // A valid byte registration is not successful scientific admission. No
  // fallback, coercion, or synthetic replacement may repair an invalid package.
  const invalidDoc = JSON.parse(nativeBytes);
  delete invalidDoc.observation_document.observations[0].standard_deviation;
  const invalidNative = await register(a,aProject,Buffer.from(JSON.stringify(invalidDoc)),nativeFormat);
  const invalidNativeRun = await request(a,"/api/runs",201,config(invalidNative,aProject));
  await processQueuedRun(invalidNativeRun.run.id);
  const invalidNativeDone = await details(a,invalidNativeRun.run.id);
  assert.equal(invalidNativeDone.run.status,"failed");
  assert.equal(invalidNativeDone.jobs[0].status,"failed");
  assert.match(invalidNativeDone.jobs[0].last_error,/ERT_OBSERVATION_PACKAGE_INVALID/);
  assert.equal(invalidNativeDone.dataset_revision,null);
  assert.equal(invalidNativeDone.artifacts.length,0);
  assertUnnormalizedDataset((await request(a,"/api/datasets",200)).find(d=>d.id===invalidNative.id));

  const invalidNativeFormat = await register(a,aProject,fixture,nativeFormat);
  const invalidNativeFormatRun = await request(a,"/api/runs",201,config(invalidNativeFormat,aProject));
  await processQueuedRun(invalidNativeFormatRun.run.id);
  const invalidNativeFormatDone = await details(a,invalidNativeFormatRun.run.id);
  assert.equal(invalidNativeFormatDone.run.status,"failed");
  assert.equal(invalidNativeFormatDone.dataset_revision,null);
  assert.equal(invalidNativeFormatDone.artifacts.length,0);
  assert.match(invalidNativeFormatDone.jobs[0].last_error,/ERT_OBSERVATION_PACKAGE_INVALID/);
  await request(a,"/api/runs",400,{...config(native,aProject),workflow_name:"ert_inversion"});
  console.log("PASS R09C.1B invalid uncertainty and mislabeled legacy bytes fail closed; inversion remains disabled");
  if (process.env.GEO_R10A_WORKER_IMAGE) {
    assert.equal(releaseImageRuns, 3, "Expected real worker image first-run, retry and expired lease recovery");
  }


}
