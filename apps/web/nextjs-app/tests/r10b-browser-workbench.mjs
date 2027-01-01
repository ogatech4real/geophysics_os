// Browser acceptance against the same disposable Supabase stack and built worker.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash, randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { chromium } from "playwright";
import { unzipSync } from "fflate";

const sha = bytes=>createHash("sha256").update(bytes).digest("hex");

export async function verifyBrowserWorkbench({base,user,other,project,request}) {
  assert.equal(process.env.GITHUB_ACTIONS,"true");
  assert.equal(process.env.GEO_R09A_QA,"1");
  assert.equal(process.env.GEO_R10B_BROWSER_QA,"1");
  assert.equal(process.env.NEXT_PUBLIC_SUPABASE_URL,"http://127.0.0.1:54321");
  assert.equal(new URL(base).hostname,"127.0.0.1");
  const image=process.env.GEO_R10A_WORKER_IMAGE;
  assert.equal(image,"geophos-worker:"+process.env.GITHUB_SHA);
  const fixture=readFileSync(resolve("../../../workers/python/tests/fixtures/syscal_sample.csv"));
  const name="geophos-r10b-"+randomUUID();
  const browser=await chromium.launch({headless:true});
  try {
    async function contextFor(account) {
      const context=await browser.newContext({acceptDownloads:true});
      // The same real SSR session cookies as the HTTP tests. No service secret
      // or process environment is passed to browser JavaScript.
      await context.addCookies(account.jar.cookies.getAll().map(({name,value})=>({name,value:encodeURIComponent(value),url:base})));
      return context;
    }
    const context=await contextFor(user), page=await context.newPage();
    page.setDefaultTimeout(30000);
    async function submit(bytes,filename) {
      await page.goto(base+"/projects/"+project.id);
      await page.getByLabel("Format",{exact:true}).selectOption("csv");
      await page.getByLabel("Dataset file").setInputFiles({name:filename,mimeType:"text/csv",buffer:bytes});
      await page.getByRole("button",{name:"Run ERT QC",exact:true}).click();
      await page.waitForURL(/\/runs\/[a-f0-9-]{36}$/, {timeout:60000});
      return new URL(page.url()).pathname.split("/").pop();
    }
    const runId=await submit(fixture,"valid-ert.csv");
    await page.getByTestId("run-status").getByText("Queued",{exact:true}).waitFor();
    assert.equal(await page.getByRole("button",{name:"Download verified QC bundle"}).count(),0);
    const route="/api/runs/export-manifest?run_id="+runId;
    await request(user,route,409);
    // A fresh worker starts only after observing the real queued state.
    const launched=spawnSync("docker",["run","-d","--network","host","--name",name,
        "--memory=512m","--memory-swap=512m","--cpus=1",
        "--cap-drop=ALL","--security-opt=no-new-privileges=true",
        "--read-only","--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777",
      "-e","SUPABASE_URL","-e","SUPABASE_SERVICE_ROLE_KEY","-e","WORKER_ID=r10b-browser-ci",
      "-e","HEALTH_PORT=18083","-e","OPENAI_API_KEY=",image],
      {env:{...process.env,SUPABASE_URL:"http://127.0.0.1:54321"},encoding:"utf8",timeout:30000});
    assert.equal(launched.status,0,"Browser QA worker launch failed");
    await page.getByTestId("run-status").getByText("Succeeded",{exact:true}).waitFor({timeout:120000});
    await page.getByTestId("qc-summary-verified").waitFor({timeout:60000});
    const descriptor=await request(user,route,200);
    const details=await request(user,"/api/runs/details?run_id="+runId,200);
    assert.equal(descriptor.manifest.config_hash,details.run.config_hash);
    assert.equal(descriptor.manifest.worker_version,process.env.GITHUB_SHA);
    assert.equal(descriptor.manifest.engine_version,process.env.GITHUB_SHA);
    await request(other,route,404);
    await request(null,route,401);
    const otherContext=await contextFor(other), otherPage=await otherContext.newPage();
    await otherPage.goto(base+"/runs/"+runId);
    await otherPage.getByText("Run not found",{exact:true}).waitFor();
    assert.equal(await otherPage.getByRole("button",{name:"Download verified QC bundle"}).count(),0);
    await otherContext.close();

    const downloaded=page.waitForEvent("download",{timeout:90000});
    await page.getByRole("button",{name:"Download verified QC bundle"}).click();
    const download=await downloaded;
    assert.equal(download.suggestedFilename(),"geophysics-ert-qc-"+runId+".zip");
    const files=unzipSync(readFileSync(await download.path()));
    const manifest=JSON.parse(Buffer.from(files["manifest.json"]).toString("utf8"));
    assert.equal(manifest.run_id,runId);
    assert.equal(manifest.config_hash,details.run.config_hash);
    assert.equal(manifest.field_inversion_qualified,false);
    assert.deepEqual(Object.keys(files).sort(),["manifest.json",...manifest.files.map(f=>f.name)].sort());
    assert.deepEqual(Buffer.from(files["input/raw.csv"]),fixture);
    assert.ok(manifest.files.some(f=>f.role==="qc_plot"));
    for(const f of manifest.files) {
      assert.equal(sha(files[f.name]),f.sha256);
      assert.equal(files[f.name].length,f.size_bytes);
    }
    assert.equal(sha(files["data/normalized.json"]),details.dataset_revision.normalized_dataset_sha256);
    assert.equal(sha(files["qc/qc_summary.json"]),details.dataset_revision.qc_summary_sha256);
    assert.ok(!("locations" in manifest) && !JSON.stringify(manifest).includes("signedUrl"));
    console.log("PASS R10B browser upload, observed queue, authentic worker completion, verified QC summary, exact ZIP hashes and cross-tenant denial");

    const badId=await submit(Buffer.from("not,an,ert,file\ninvalid,data\n"),"invalid-ert.csv");
    await page.getByTestId("run-status").getByText("Failed",{exact:true}).waitFor({timeout:120000});
    await page.getByText("Processing failed. No successful QC publication is available.",{exact:false}).waitFor();
    assert.equal(await page.getByRole("button",{name:"Download verified QC bundle"}).count(),0);
    await request(user,"/api/runs/export-manifest?run_id="+badId,409);
    console.log("PASS R10B failed browser run has no export or successful QC publication");
  } finally {
    spawnSync("docker",["rm","-f",name],{stdio:"ignore",timeout:30000});
    await browser.close();
  }
}
