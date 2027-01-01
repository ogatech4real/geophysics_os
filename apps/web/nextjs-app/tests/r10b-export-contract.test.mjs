import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { unzipSync } from "fflate";
import { hashConfig } from "../src/lib/utils/hashing.ts";
import { buildExportDescriptor } from "../src/lib/export/build-manifest.ts";
import { createVerifiedArchive, verifiedBytes } from "../src/lib/export/browser-export.ts";
import { MAX_EXPORT_FILE_BYTES } from "../src/lib/export/manifest.ts";

const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const uid = n => `00000000-0000-4000-8000-${String(n).padStart(12,"0")}`;
function fixture(runId = uid(3), attempt = 1, format = "csv") {
  const owner = uid(1), datasetId = uid(2), projectId = uid(4);
  const tenant = {created_by:owner,workspace_id:uid(5)};
  const versions = {workflow_version:"ert_qc@0.1.0",engine_version:"engine",worker_version:"worker"};
  const raw = Buffer.from("a,b,m,n,rho\n1,2,3,4,100\n"), normalized = Buffer.from('{"measurements":[100]}');
  const summary = Buffer.from('{"metrics":{"measurement_count":1},"flags":[]}'), plot = Buffer.from("png-fixture");
  const rawHash = sha(raw), normHash = sha(normalized), summaryHash = sha(summary);
  const rawPath = `${owner}/${datasetId}/${rawHash}/raw`;
  const normPath = `${owner}/${datasetId}/${runId}/attempt-${attempt}/${normHash}/normalized.json`;
  const input = {...tenant,dataset_id:datasetId,project_id:projectId,format,raw_sha256:rawHash,size_bytes:raw.length,snapshot_uri:"supabase://datasets-input/"+rawPath};
  const config = {dataset_id:datasetId,input_revision_id:datasetId,format,raw_sha256:rawHash,raw_uri:input.snapshot_uri};
  const run = {...tenant,...versions,id:runId,dataset_id:datasetId,project_id:projectId,input_revision_id:datasetId,workflow_name:"ert_qc",status:"succeeded",config,config_hash:hashConfig(config)};
  const revision = {...tenant,...versions,run_id:runId,dataset_id:datasetId,project_id:projectId,input_revision_id:datasetId,attempt,
    raw_dataset_sha256:rawHash,normalized_dataset_sha256:normHash,normalized_uri:"supabase://datasets-norm/"+normPath,qc_summary_sha256:summaryHash,config_hash:run.config_hash,published_at:"2027-01-01T00:00:00Z"};
  const artifacts = [
    [summary,"qc_summary","qc_summary/qc_summary.json","application/json"],
    [plot,"qc_plot","plots/qc_plot_histogram.png","image/png"],
  ].map(([bytes,type,name,content_type])=>{
    const hash=sha(bytes),path=`${owner}/${runId}/attempt-${attempt}/${hash}/${name}`;
    return {...tenant,run_id:runId,bucket:"artifacts",type,path,uri:"supabase://artifacts/"+path,content_sha256:hash,
      metadata:{content_type,bytes:bytes.length,engine_version:"engine",worker_version:"worker",attempt,
        config_hash:run.config_hash,input_revision_id:datasetId,raw_sha256:rawHash,normalized_sha256:normHash}};
  });
  const job = {...tenant,run_id:runId,kind:"workflow",status:"succeeded",attempts:attempt,completion_manifest:{
    artifacts:artifacts.map(({type,path,content_sha256,metadata})=>({type,path,content_sha256,metadata:{...metadata}})),
    dataset:{id:datasetId,raw_dataset_sha256:rawHash,normalized_dataset_sha256:normHash,normalized_uri:revision.normalized_uri}}};
  const bytesByHash = new Map([raw,normalized,summary,plot].map(bytes=>[sha(bytes),bytes]));
  return {owner,run,input,revision,jobs:[job],artifacts,bytesByHash};
}
const build = f => buildExportDescriptor(f.owner,f.run,f.input,f.revision,f.jobs,f.artifacts);
test("exact immutable publication and historical retry paths",()=>{
  const f=fixture(), first=build(f), later=build(fixture(uid(6),2));
  assert.equal(first.manifest.files.length,4);
  assert.equal(first.manifest.field_inversion_qualified,false);
  assert.notEqual(first.locations.find(x=>x.bucket==="datasets-norm").path,later.locations.find(x=>x.bucket==="datasets-norm").path);
  assert.equal(build(f).manifest.config_hash,first.manifest.config_hash);
  assert.equal(build(fixture(uid(7),1,"ert-observation-package/v1")).manifest.files.find(x=>x.role==="raw_input").name,"input/raw.json");
  assert.deepEqual(build({...f,artifacts:[...f.artifacts].reverse()}),first);
});
test("fails closed for inconsistent, foreign or uncommitted linkage",()=>{
  const changes=[
    f=>f.run.status="queued",f=>f.run.status="failed",f=>f.run.workflow_name="ert_inversion",
    f=>f.owner=uid(9),f=>f.input.workspace_id=uid(9),f=>f.revision.run_id=uid(9),
    f=>f.run.config.extra=true,f=>f.input.snapshot_uri="supabase://datasets-raw/bad",
    f=>f.jobs[0].attempts++,f=>f.jobs[0].status="running",f=>f.jobs[0].completion_manifest=null,
    f=>f.artifacts.pop(),f=>f.artifacts[0].content_sha256="a".repeat(64),
    f=>f.artifacts[0].metadata.normalized_sha256="a".repeat(64),
    f=>f.artifacts[0].metadata.bytes++,f=>f.artifacts[1].path="../escape.png",
    f=>f.revision.normalized_dataset_sha256="a".repeat(64),
    f=>f.input.size_bytes=MAX_EXPORT_FILE_BYTES+1,
  ];
  for(const change of changes){const f=fixture();change(f);assert.throws(()=>build(f));}
});
test("stream verifies digest, length and bounded bytes before export",async()=>{
  const bytes=Buffer.from("committed");
  const file={name:"qc/qc_summary.json",role:"qc_summary",size_bytes:bytes.length,sha256:sha(bytes)};
  assert.deepEqual(Buffer.from(await verifiedBytes(new Response(bytes),file,100)),bytes);
  await assert.rejects(()=>verifiedBytes(new Response("tampered!"),file,100),/SHA-256/);
  await assert.rejects(()=>verifiedBytes(new Response("x"),file,100),/length/);
  await assert.rejects(()=>verifiedBytes(new Response(bytes),file,3),/exceeds/);
  await assert.rejects(()=>verifiedBytes(new Response(null,{status:404}),file,100),/downloaded/);
});
test("repeated archives have identical bytes, exact files and portable SHA-256 manifest",async()=>{
  const f=fixture(), descriptor=build(f);
  const read=(file,_location,budget)=>verifiedBytes(new Response(f.bytesByHash.get(file.sha256)),file,budget);
  const archive=await createVerifiedArchive(descriptor,read);
  assert.deepEqual(await createVerifiedArchive(descriptor,read),archive);
  const extracted=unzipSync(archive), manifest=JSON.parse(Buffer.from(extracted["manifest.json"]).toString());
  assert.equal(manifest.run_id,f.run.id);
  assert.deepEqual(Object.keys(extracted).sort(),["manifest.json",...manifest.files.map(file=>file.name)].sort());
  for(const file of manifest.files){
    assert.equal(sha(extracted[file.name]),file.sha256);
    assert.equal(extracted[file.name].length,file.size_bytes);
  }
  assert.ok(!("locations" in manifest));
  assert.ok(!JSON.stringify(manifest).includes("signedUrl"));
  await assert.rejects(()=>createVerifiedArchive(descriptor,(file,_loc,budget)=>verifiedBytes(new Response("changed"),file,budget)));
  const bad=structuredClone(descriptor);bad.manifest.files[0].name="../escape";
  await assert.rejects(()=>createVerifiedArchive(bad,read));
  const missing=structuredClone(descriptor);missing.manifest.files=missing.manifest.files.filter(f=>f.role!=="qc_summary");missing.locations=missing.locations.filter(f=>f.name!=="qc/qc_summary.json");
  await assert.rejects(()=>createVerifiedArchive(missing,read));
});
