// Mandatory disposable release acceptance. No hosted credentials or data.
import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { createHash, randomUUID } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { basename, dirname, join, resolve } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { performance } from "node:perf_hooks";
import { createWorkerProxy } from "./r10c2-worker-proxy.mjs";

const local = "http://127.0.0.1:54321";
const cap = 512 * 1024 * 1024;
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const now = () => Math.round(performance.now());
const elapsed = since => Math.max(1, now() - since);
const exec = promisify(execFile);
async function docker(args, env = process.env) {
  try {
    return (await exec("docker",args,{env,timeout:30000,maxBuffer:1024*1024})).stdout.trim();
  } catch {
    throw new Error("Docker operation failed: " + args[0]); // Never emit environment or raw output.
  }
}
async function until(label, check, timeout = 60000) {
  const deadline = performance.now() + timeout;
  do {
    const result = await check();
    if (result) return result;
    await delay(500);
  } while (performance.now() < deadline);
  throw new Error("R10C2 timeout: " + label);
}
async function health(port,path) {
  try {
    const r = await fetch("http://127.0.0.1:"+port+path,{signal:AbortSignal.timeout(2000)});
    await r.body?.cancel();
    return r.status;
  } catch { return 0; }
}

export function workload(csv, rows) {
  assert.ok([5,500,5000].includes(rows));
  const [header,...data] = csv.toString("utf8").trim().split(/\r?\n/);
  assert.equal(data.length,5);
  return Buffer.from([header,...Array.from({length:rows},(_,i)=>data[i%5]),""].join("\n"));
}

// Read kernel cgroup-v2 accounting (peak includes the small measurement process).
const cgProbe = [
  "import json,os,pathlib",
  "p=pathlib.Path('/sys/fs/cgroup')",
  "read=lambda n:(p/n).read_text().strip()",
  "kv=lambda n:dict((k,int(v)) for k,v in (line.split() for line in read(n).splitlines()))",
  "status=dict(line.split(':',1) for line in pathlib.Path('/proc/1/status').read_text().splitlines() if ':' in line)",
  "mounts={f[4]: (f[5].split(','), f[f.index('-')+1]) for line in pathlib.Path('/proc/1/mountinfo').read_text().splitlines() if (f:=line.split())}",
  "tmp=os.statvfs('/tmp')",
  "filesystem=dict(tmp_capacity_bytes=tmp.f_blocks*tmp.f_frsize,root_read_only='ro' in mounts['/'][0],tmpfs=mounts['/tmp'][1]=='tmpfs',tmp_mount_flags=sorted(set(mounts['/tmp'][0]) & {'rw','noexec','nosuid','nodev'}))",
  "security=dict(cap_eff=int(status['CapEff'].strip(),16),cap_bnd=int(status['CapBnd'].strip(),16),no_new_privs=int(status['NoNewPrivs'].strip()),seccomp=int(status['Seccomp'].strip()))",
  "print(json.dumps(dict(security=security,filesystem=filesystem,memory_peak_bytes=int(read('memory.peak')),memory_limit_bytes=int(read('memory.max')),oom_kill=kv('memory.events')['oom_kill'],cpu_usage_usec=kv('cpu.stat')['usage_usec'],cpu_max=read('cpu.max'))))",
].join("\n");

export async function verifyOperationalReadiness({makeUser,request,ok,admin}) {
  const qa = resolve(process.env.QA_DIR || ".");
  const runner = resolve(process.env.RUNNER_TEMP || ".");
  const evidence = resolve(process.env.RELEASE_EVIDENCE || ".");
  const revision = process.env.GITHUB_SHA;
  assert.ok(process.env.GITHUB_ACTIONS === "true" && process.env.GEO_R09A_QA === "1"
    && process.env.GEO_R10C2_QA === "1" && process.env.NEXT_PUBLIC_SUPABASE_URL === local
    && dirname(qa) === runner && basename(qa).startsWith("geophos-r09a.")
    && existsSync(join(qa,".r09a-disposable")) && !existsSync(join(qa,"supabase/.temp/project-ref"))
    && evidence === join(runner,"geophos-release-evidence")
    && /^[0-9a-f]{40}$/.test(revision) && !process.env.OPENAI_API_KEY,
    "Refusing R10C2 outside the guarded disposable release job");
  const image = process.env.GEO_R10A_WORKER_IMAGE;
  assert.equal(image,"geophos-worker:"+revision);
  const imageId = await docker(["image","inspect","--format","{{.Id}}",image]);
  assert.match(imageId,/^sha256:[0-9a-f]{64}$/);
  assert.equal(JSON.parse(readFileSync(join(evidence,"worker-image-inspect.json"),"utf8"))[0].Id,imageId);
  const containers = new Set(), proxies = new Set();
  const report = {schema:"geophysics-os/operational-readiness/v2",source_revision:revision,
    worker_image_id:imageId,ci_run_id:process.env.GITHUB_RUN_ID,ci_run_attempt:process.env.GITHUB_RUN_ATTEMPT,
    scope:"disposable_only",scientific_scope:"ert_qc_only",deployment_authorized:false,
    profile:{memory_bytes:cap,cpu_count:1},capacity:null,interruption:null,dependencies:null,rollback:null};
  const repo = resolve("../../..");
  const csv = readFileSync(join(repo,"workers/python/tests/fixtures/syscal_sample.csv"));
  const native = readFileSync(join(repo,"apps/web/nextjs-app/public/examples/ert-observation-package-v1.json"));
  const nativeRows = JSON.parse(native).observation_document.observations.length;
  assert.ok(nativeRows>0);

  async function proxy() {
    const p = await createWorkerProxy(local);
    proxies.add(p);
    return p;
  }
  async function start(port,p = null,batchLimit = 0) {
    const id = "r10c2-"+randomUUID();
    const w = {id,port,started:now()};
    containers.add(id); // Register before launch, including partial failure.
    await docker(["run","-d","--network","host","--name",id,"--label","geophos.qa=r10c2",
      "--memory=512m","--memory-swap=512m","--cpus=1",
      "--cap-drop=ALL","--security-opt=no-new-privileges=true",
      "--read-only","--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777",
      "-e","SUPABASE_URL","-e","SUPABASE_SERVICE_ROLE_KEY","-e","WORKER_ID",
      "-e","HEALTH_PORT="+port,"-e","OPENAI_API_KEY=",imageId,...(batchLimit ? ["python","-m","worker.main","--mode","batch","--max-jobs",String(batchLimit),"--claim-window-seconds","120"] : [])],
      {...process.env,SUPABASE_URL:p?.origin ?? local,WORKER_ID:id});
    return w;
  }
  async function inspect(w) {
    const [actual,memory,swap,cpu,oom,running,readonly] = (await docker(["inspect","--format",
      "{{.Image}} {{.HostConfig.Memory}} {{.HostConfig.MemorySwap}} {{.HostConfig.NanoCpus}} {{.State.OOMKilled}} {{.State.Running}} {{.HostConfig.ReadonlyRootfs}}",w.id])).split(" ");
    assert.equal(actual,imageId);
    assert.equal(Number(memory),cap);
    assert.equal(Number(swap),cap);
    assert.equal(Number(cpu),1e9);
    assert.equal(oom,"false");
    assert.equal(readonly,"true");
    return running === "true";
  }
  async function metrics(w) {
    assert.ok(await inspect(w));
    const m = JSON.parse(await docker(["exec",w.id,"python","-c",cgProbe]));
    assert.deepEqual(m.security,{cap_eff:0,cap_bnd:0,no_new_privs:1,seccomp:2},
      "Actual worker process must have no Linux capabilities or privilege elevation");
    assert.deepEqual(m.filesystem,{root_read_only:true,tmpfs:true,tmp_capacity_bytes:128*1024*1024,tmp_mount_flags:["nodev","noexec","nosuid","rw"]});
    assert.equal(m.memory_limit_bytes,cap);
    assert.ok(Number.isSafeInteger(m.memory_peak_bytes) && m.memory_peak_bytes>0 && m.memory_peak_bytes<cap);
    assert.equal(m.oom_kill,0);
    assert.ok(Number.isSafeInteger(m.cpu_usage_usec) && m.cpu_usage_usec>0);
    const [quota,period] = m.cpu_max.split(" ").map(Number);
    assert.ok(quota>0 && quota===period,"Expected one CPU cgroup quota");
    return {worker_id:w.id,...m,elapsed_ms:elapsed(w.started)};
  }
  async function ready(w) {
    await until("worker readiness",async()=>await health(w.port,"/health")===200 && await health(w.port,"/ready")===200);
  }
  async function remove(w) {
    await docker(["rm","-f",w.id]);
    containers.delete(w.id);
  }
  async function job(f) {
    return ok(await admin.from("jobs").select("*").eq("id",f.jobId).single(),"Read fixture job");
  }
  async function waitDone(fixtures,timeout=240000) {
    return until("bounded fixture completion",async()=>{
      const rows=await Promise.all(fixtures.map(job));
      for(const r of rows) assert.ok(!["failed","cancelled"].includes(r.status),"Fixture job failed");
      return rows.every(r=>r.status==="succeeded") ? rows : null;
    },timeout);
  }
  async function tenant(label) {
    const user = await makeUser(label);
    const project = await request(user,"/api/projects",201,{name:"R10C2 "+label});
    return {user,project};
  }
  async function enqueue(t,bytes,rows,format="csv") {
    const contentType = format === "csv" ? "text/csv" : "application/json";
    const path=t.user.id+"/"+t.project.id+"/r10c2-"+randomUUID()+(format==="csv"?".csv":".json");
    ok(await t.user.sdk.storage.from("datasets-raw").upload(path,new Blob([bytes],{type:contentType}),
      {contentType,upsert:false}),"Upload capacity fixture");
    const dataset=await request(t.user,"/api/datasets",201,{project_id:t.project.id,method:"ert",
      format,raw_uri:"supabase://datasets-raw/"+path});
    assert.equal(dataset.input_revision.raw_sha256,hash(bytes));
    const queued=await request(t.user,"/api/runs",201,{project_id:t.project.id,workflow_name:"ert_qc",
      config:{dataset_id:dataset.id}});
    assert.equal(queued.run.status,"queued");
    return {t,runId:queued.run.id,jobId:queued.job_id,datasetId:dataset.id,rawHash:hash(bytes),
      bytes:bytes.length,rows,format,queuedAt:now()};
  }
  async function verified(f,attempt,other) {
    const d=await request(f.t.user,"/api/runs/details?run_id="+f.runId,200);
    assert.equal(d.run.status,"succeeded");
    assert.equal(d.run.worker_version,revision);
    assert.equal(d.run.engine_version,revision);
    assert.equal(d.jobs.length,1);
    const j=d.jobs[0];
    assert.equal(j.id,f.jobId);
    assert.equal(j.attempts,attempt);
    assert.equal(j.status,"succeeded");
    assert.equal(j.lease_expires_at,null);
    assert.equal(d.dataset_revision.attempt,attempt);
    assert.equal(d.dataset_revision.input_revision_id,f.datasetId);
    assert.equal(d.input_revision.raw_sha256,f.rawHash);
    assert.equal(d.artifacts.length,f.format==="csv"?4:1);
    const desc=await request(f.t.user,"/api/runs/export-manifest?run_id="+f.runId,200);
    const {manifest,locations}=desc;
    assert.equal(manifest.attempt,attempt);
    assert.equal(manifest.scientific_scope,"ert_qc_only");
    assert.equal(manifest.field_inversion_qualified,false);
    assert.equal(manifest.files.length,d.artifacts.length+2);
    assert.equal(manifest.files.find(x=>x.role==="raw_input").sha256,f.rawHash);
    for(const file of manifest.files) {
      const loc=locations.find(x=>x.name===file.name);
      assert.ok(loc);
      const signed=await request(f.t.user,"/api/storage/signed-download",200,
        {bucket:loc.bucket,path:loc.path,expiresIn:60});
      const url=new URL(signed.signedUrl);
      assert.equal(url.origin,local);
      assert.ok(url.pathname.startsWith("/storage/v1/"));
      const r=await fetch(url,{redirect:"manual",signal:AbortSignal.timeout(15000)});
      assert.equal(r.status,200);
      const bytes=Buffer.from(await r.arrayBuffer());
      assert.equal(hash(bytes),file.sha256);
      if(file.size_bytes!==null) assert.equal(bytes.length,file.size_bytes);
      if(file.role==="qc_summary")
        assert.equal(JSON.parse(bytes).metrics.measurement_count,f.rows);
    }
    await request(other.user,"/api/runs/export-manifest?run_id="+f.runId,404);
    const queueMs=Date.parse(d.run.started_at)-Date.parse(j.created_at);
    const runMs=Date.parse(d.run.finished_at)-Date.parse(d.run.started_at);
    assert.ok(Number.isFinite(queueMs) && queueMs>=0 && Number.isFinite(runMs) && runMs>=0);
    return {run_id:f.runId,job_id:f.jobId,tenant:f.t.user.id,format:f.format,rows:f.rows,bytes:f.bytes,
      attempt,worker_id:j.completion_worker_id,queue_ms:queueMs,run_ms:runMs,
      raw_sha256:f.rawHash,manifest_sha256:hash(JSON.stringify(manifest)),verified_files:manifest.files.length};
  }
  async function allTerminal() {
    const active=ok(await admin.from("jobs").select("id").eq("kind","workflow").in("status",["queued","running"]),
      "Check disposable queue boundary");
    assert.equal(active.length,0,"Unexpected active fixture before/after R10C2 phase");
  }
  let stage="queue_boundary";
  try {
    await allTerminal();
    stage="capacity";
    const a=await tenant("capacity-a"), b=await tenant("capacity-b"), drill=await tenant("recovery");
    // Concurrent tenant submissions; each tenant's cookie jar is used sequentially.
    // No worker exists yet, so the backlog is observable before processing.
    async function backlog(t) {
      const fixtures=[];
      for(const rows of [5,500,5000]) fixtures.push(await enqueue(t,workload(csv,rows),rows));
      fixtures.push(await enqueue(t,native,nativeRows,"ert-observation-package/v1"));
      return fixtures;
    }
    const fixtures=(await Promise.all([backlog(a),backlog(b)])).flat();
    assert.equal(new Set(fixtures.map(f=>f.jobId)).size,8);
    assert.ok((await Promise.all(fixtures.map(job))).every(j=>j.status==="queued" && j.attempts===0));
    const p1=await proxy(),p2=await proxy();
    p1.arm(); p2.arm();
    const started=now();
    const [w1,w2]=await Promise.all([start(18101,p1),start(18102,p2)]);
    const claims=await until("two concurrent real claims",()=>p1.claim()&&p2.claim()&&[p1.claim(),p2.claim()],20000);
    assert.notEqual(claims[0].id,claims[1].id);
    for(const [i,w] of [w1,w2].entries()){
      const f=fixtures.find(x=>x.jobId===claims[i].id);
      assert.ok(f);
      const j=await job(f);
      assert.equal(j.status,"running"); assert.equal(j.locked_by,w.id); assert.equal(j.attempts,1);
    }
    p1.release(); p2.release();
    await Promise.all([ready(w1),ready(w2)]);
    await waitDone(fixtures);
    const wall=elapsed(started);
    const resources=await Promise.all([metrics(w1),metrics(w2)]);
    const runs=[];
    for(const f of fixtures) runs.push(await verified(f,1,f.t===a?b:a));
    assert.deepEqual(new Set(runs.map(r=>r.worker_id)),new Set([w1.id,w2.id]));
    report.capacity={jobs:8,tenants:2,simultaneous_claims:2,wall_ms:wall,workers:resources,runs};
    await allTerminal();
    await remove(w2); // Return to one replica; no queue or publication state is reset.
    console.log("PASS R10C2 bounded mixed workload, two workers under resource caps, eight verified publications");

    // Database-path failure: real worker stays alive, readiness fails, queued work cannot be claimed.
    stage="database_fault";
    p1.fault("database");
    const dbStart=now();
    await until("database readiness failure",async()=>await health(w1.port,"/ready")===503 && p1.rejected("database")>0);
    assert.equal(await health(w1.port,"/health"),200);
    const outage=await enqueue(drill,workload(csv,5),5);
    const before=p1.rejected("claims");
    await until("polling during database outage",()=>p1.rejected("claims")>before);
    const blocked=await job(outage);
    assert.equal(blocked.status,"queued"); assert.equal(blocked.attempts,0);
    const dbDown=elapsed(dbStart);
    p1.fault(null);
    const dbRecovery=now();
    await ready(w1);
    const dbReady=elapsed(dbRecovery);
    await waitDone([outage]);
    const dbRun=await verified(outage,1,b);
    assert.equal(dbRun.worker_id,w1.id);
    await allTerminal();

    // Storage-path failure separately; the dependency probe must fail closed,
    // then the very same process must return to readiness and complete fresh work.
    stage="storage_retry";
    p1.fault("storage");
    const stStart=now();
    await until("storage readiness failure",async()=>await health(w1.port,"/ready")===503 && p1.rejected("storage")>0);
    assert.equal(await health(w1.port,"/health"),200);
    const storage=await enqueue(drill,workload(csv,500),500);
    const retry=await until("storage failure scheduled real retry",async()=>{
      const j=await job(storage);
      assert.notEqual(j.status,"failed","Transient input outage must not immediately fail");
      return j.status==="queued" && j.attempts===1 && j.next_run_at ? j:null;
    });
    assert.ok(p1.rejected("input")>0,"Expected real immutable input download failure");
    assert.match(retry.last_error,/Storage download failed/i);
    const stDown=elapsed(stStart);
    p1.fault(null);
    const stRecovery=now();
    await ready(w1);
    const stReady=elapsed(stRecovery);
    await waitDone([storage]);
    const stRun=await verified(storage,2,b);
    assert.equal(stRun.worker_id,w1.id);
    // Persistent storage outage must exhaust the real three-attempt budget,
    // then leave no revision, artifacts or export. Use the native path too.
    stage="storage_retry_exhaustion";
    p1.fault("storage");
    const exhaustStart=now();
    await until("persistent storage readiness failure",async()=>await health(w1.port,"/ready")===503);
    const inputBefore=p1.rejected("input");
    const exhausted=await enqueue(drill,native,nativeRows,"ert-observation-package/v1");
    const exhaustedJob=await until("bounded retry exhaustion",async()=>{
      const j=await job(exhausted);
      return j.status==="failed"?j:null;
    },120000);
    assert.equal(exhaustedJob.attempts,3);
    assert.equal(exhaustedJob.lease_expires_at,null);
    assert.ok(p1.rejected("input")>=inputBefore+3);
    const failed=await request(drill.user,"/api/runs/details?run_id="+exhausted.runId,200);
    assert.equal(failed.run.status,"failed");
    assert.equal(failed.dataset_revision,null);
    assert.equal(failed.artifacts.length,0);
    await request(drill.user,"/api/runs/export-manifest?run_id="+exhausted.runId,409);
    assert.equal(await health(w1.port,"/health"),200);
    p1.fault(null);
    await ready(w1);
    report.dependencies={database:{health:200,not_ready:503,recovered_ready:200,
      observed_failure_ms:dbDown,recovery_ms:dbReady,rejected_requests:p1.rejected("database"),
      rejected_claims:p1.rejected("claims"),queued_attempts_during_fault:0,run:dbRun},
      storage:{health:200,not_ready:503,recovered_ready:200,observed_failure_ms:stDown,recovery_ms:stReady,
        rejected_requests:p1.rejected("storage"),rejected_input_downloads:p1.rejected("input"),retry_observed:true,run:stRun,
        exhaustion:{run_id:exhausted.runId,job_id:exhausted.jobId,attempts:3,status:"failed",
          revision_count:0,artifact_count:0,export_status:409,elapsed_ms:elapsed(exhaustStart)}},
      worker:await metrics(w1)};
    await allTerminal();
    await remove(w1);
    console.log("PASS R10C2 separate database/storage worker-path outages, liveness, readiness and recovery");

    // Interrupt the real worker precisely after the DB commits its lease, but
    // before the claim response reaches the worker. No fabricated job claim.
    stage="worker_interruption";
    const crash=await enqueue(drill,workload(csv,5),5);
    const p3=await proxy(); p3.arm();
    const old=await start(18103,p3);
    const claim=await until("interruptible committed claim",()=>p3.claim(),20000);
    assert.equal(claim.id,crash.jobId);
    const claimed=await job(crash);
    assert.equal(claimed.locked_by,old.id); assert.equal(claimed.attempts,1);
    assert.equal(claimed.status,"running");
    await docker(["kill","--signal=KILL",old.id]);
    assert.equal(await inspect(old),false);
    assert.equal(await docker(["inspect","--format","{{.State.ExitCode}}",old.id]),"137");
    await remove(old);
    const interrupted=await request(drill.user,"/api/runs/details?run_id="+crash.runId,200);
    assert.equal(interrupted.dataset_revision,null);
    assert.equal(interrupted.artifacts.length,0);
    await request(drill.user,"/api/runs/export-manifest?run_id="+crash.runId,409);
    // Deliberately advance only this disposable fixture's deadline; the real
    // five-minute lease duration is not measured. Real expiry/requeue/backoff
    // and fenced attempt-2 publication are executed by the replacement image.
    const modified=ok(await admin.from("jobs").update({lease_expires_at:new Date(Date.now()-1000).toISOString()})
      .eq("id",crash.jobId).eq("status","running").eq("locked_by",old.id).eq("attempts",1).select("id"),
      "Expire one isolated interrupted lease");
    assert.equal(modified.length,1);
    const recoveryStart=now();
    const replacement=await start(18104);
    const requeued=await until("real lease expiry and backoff",async()=>{
      const j=await job(crash);
      return j.status==="queued" && j.attempts===1 && j.next_run_at && j.locked_by===null ? j:null;
    },60000);
    assert.ok(Date.parse(requeued.next_run_at)>Date.parse(claimed.locked_at));
    await ready(replacement);
    await waitDone([crash]);
    const recovered=await verified(crash,2,b);
    assert.equal(recovered.worker_id,replacement.id);
    assert.equal(ok(await admin.rpc("renew_workflow_lease",{p_job_id:crash.jobId,p_worker_id:old.id,p_attempt:1}),
      "Reject stale interrupted lease"),false);
    const finalJob=await job(crash);
    assert.equal(ok(await admin.rpc("publish_workflow_outputs",{
      p_job_id:crash.jobId,p_worker_id:old.id,p_attempt:1,
      p_artifacts:finalJob.completion_manifest.artifacts,p_dataset:finalJob.completion_manifest.dataset,
      p_worker_version:revision,p_engine_version:revision,
    }),"Reject stale interrupted publication"),false);
    report.interruption={signal:"KILL",exit_code:137,interrupted_worker_id:old.id,claim_attempt:1,uncommitted_publications:0,
      lease_deadline_accelerated:true,real_backoff_observed:true,stale_renewal_rejected:true,
      stale_publication_rejected:true,recovery_ms:elapsed(recoveryStart),run:recovered};
    console.log("PASS R10C2 real worker interruption, lease recovery, stale fencing and attempt-2 verified publication");

    // Operational configuration rollback: the replacement is the exact same
    // image, direct dependency route, one replica, original resource profile.
    // Re-read previously published immutable results after restart.
    stage="operational_rollback";
    const retained=await verified(fixtures[0],1,b);
    assert.equal(retained.manifest_sha256,runs[0].manifest_sha256);
    const after=await enqueue(a,workload(csv,5),5);
    await waitDone([after]);
    const rollback=await verified(after,1,b);
    assert.equal(rollback.worker_id,replacement.id);
    report.rollback={kind:"same_image_direct_route_single_replica",replicas:1,
      previous_manifest_sha256:runs[0].manifest_sha256,retained_manifest_sha256:retained.manifest_sha256,
      worker:await metrics(replacement),run:rollback,version_rollback_tested:false,database_restore_tested:false};
    await allTerminal();
    await remove(replacement);
    stage="bounded_batch";
    // A finite execution must exit when idle, respect its claim limit, and
    // preserve the same immutable/fenced publication contract under overlap.
    async function exit(w,expected) {
      await until("batch process exit",async()=>!(await inspect(w)),60000);
      const code=Number(await docker(["inspect","--format","{{.State.ExitCode}}",w.id]));
      assert.equal(code,expected);
      await remove(w);
      return code;
    }
    const idleExit=await exit(await start(18105,null,4),0);
    const ba=await tenant("batch-a"), bb=await tenant("batch-b");
    const first=await enqueue(ba,workload(csv,5),5);
    const second=await enqueue(bb,native,nativeRows,"ert-observation-package/v1");
    const bp=await proxy();
    bp.fault("database");
    const faultExit=await exit(await start(18106,bp,1),1);
    assert.ok(bp.rejected("database")>0);
    assert.ok((await Promise.all([first,second].map(job))).every(j=>j.status==="queued" && j.attempts===0));
    bp.fault(null);
    const limited=await start(18106,null,1);
    const limitedExit=await exit(limited,0);
    const afterLimited=await Promise.all([first,second].map(job));
    assert.equal(afterLimited.filter(j=>j.status==="succeeded" && j.attempts===1).length,1);
    assert.equal(afterLimited.filter(j=>j.status==="queued" && j.attempts===0).length,1);
    const third=await enqueue(ba,workload(csv,500),500);
    const outstanding=[first,second].filter((_,i)=>afterLimited[i].status==="queued").concat(third);
    bp.arm();
    const overlappingA=await start(18107,bp,1);
    const held=await until("first batch committed claim",()=>bp.claim(),20000);
    assert.ok(outstanding.some(f=>f.jobId===held.id));
    const resourcesA=await metrics(overlappingA);
    const overlappingB=await start(18108,null,1);
    const overlapExitB=await exit(overlappingB,0);
    const otherFixture=outstanding.find(f=>f.jobId!==held.id);
    assert.equal((await job(otherFixture)).status,"succeeded");
    assert.equal((await job(outstanding.find(f=>f.jobId===held.id))).status,"running");
    bp.release();
    const overlapExitA=await exit(overlappingA,0);
    const batchRuns=[];
    for(const f of [first,second,third]) batchRuns.push(await verified(f,1,f.t===ba?bb:ba));
    assert.deepEqual(new Set(batchRuns.map(r=>r.worker_id)),new Set([limited.id,overlappingA.id,overlappingB.id]));
    await allTerminal();
    writeFileSync(join(evidence,"batch-readiness.json"),JSON.stringify({
      schema:"geophysics-os/batch-readiness/v2",source_revision:revision,worker_image_id:imageId,
      ci_run_id:process.env.GITHUB_RUN_ID,ci_run_attempt:process.env.GITHUB_RUN_ATTEMPT,
      scope:"disposable_only",deployment_authorized:false,
      profile:{memory_bytes:cap,cpu_count:1},idle_exit:idleExit,
      dependency_failure_exit:faultExit,attempts_preserved_during_fault:true,
      claim_limit:1,limit_exit:limitedExit,queued_after_limit:1,
      simultaneous_distinct_claims:2,overlap_exits:[overlapExitA,overlapExitB],
      overlap_resources:resourcesA,runs:batchRuns,queue_empty:true
    },null,2)+"\n",{flag:"wx"});
    console.log("PASS R10C3.1 finite worker empty exit, dependency failure, claim bound, overlapping execution and verified publications");
    for(const p of proxies) { await p.close(); proxies.delete(p); }
    report.status="passed";
    writeFileSync(join(evidence,"operational-readiness.json"),JSON.stringify(report,null,2)+"\n",{flag:"wx"});
    console.log("PASS R10C2 same-image operational rollback, preserved publication and post-recovery run");
  } catch(error) {
    // Do not serialize exceptions, request bodies, URLs or environment values.
    writeFileSync(join(evidence,"operational-readiness-failure.json"),
      JSON.stringify({...report,status:"failed",failed_stage:stage},null,2)+"\n",{flag:"wx"});
    throw error;
  } finally {
    for(const id of containers) {
      try { await docker(["rm","-f",id]); } catch { console.error("R10C2 fixture container cleanup failed"); }
    }
    for(const p of proxies) await p.close();
  }
}
