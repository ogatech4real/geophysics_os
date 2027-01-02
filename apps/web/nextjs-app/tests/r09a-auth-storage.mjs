// Real integration checks. Never run these fixtures against a hosted project.
import assert from "node:assert/strict";
import { spawn, execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { once } from "node:events";
import { existsSync } from "node:fs";
import { createServer } from "node:net";
import { basename, dirname, join, resolve } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { createClient } from "@supabase/supabase-js";
import { createServerClient } from "@supabase/ssr";
import { requestWithinProxyQuota } from "./proxy-quota.mjs";

const local = "http://127.0.0.1:54321";
const qaDir = resolve(process.env.QA_DIR || ".");
assert.ok(
  process.env.GITHUB_ACTIONS === "true" &&
  process.env.GEO_R09A_QA === "1" &&
  process.env.NEXT_PUBLIC_SUPABASE_URL === local &&
  dirname(qaDir) === resolve(process.env.RUNNER_TEMP || ".") &&
  basename(qaDir).startsWith("geophos-r09a.") &&
  existsSync(join(qaDir, ".r09a-disposable")) &&
  !existsSync(join(qaDir, "supabase/.temp/project-ref")),
  "Refusing to run outside the disposable local CI stack"
);
const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
const service = process.env.SUPABASE_SERVICE_ROLE_KEY;
assert.ok(anon && service && anon !== service, "Missing isolated Supabase credentials");
assert.ok(!process.env.OPENAI_API_KEY, "AI must be disabled for this test");

const admin = createClient(local, service, { auth: { persistSession: false, autoRefreshToken: false } });
let passed = 0;
function pass(label) {
  passed++;
  console.log("PASS", label);
}
function ok(result, label) {
  // Do not print auth, storage or signed-URL response bodies.
  assert.ok(!result.error, label + " failed");
  return result.data;
}
function cookieJar() {
  const map = new Map();
  return {
    cookies: {
      getAll: () => [...map].map(([name, value]) => ({ name, value })),
      setAll: (items) => {
        for (const { name, value, options } of items) {
          if (!value || options?.maxAge === 0) map.delete(name);
          else map.set(name, value);
        }
      },
    },
    header: () => [...map].map(([name, value]) => name + "=" + encodeURIComponent(value)).join("; "),
    accept: (headers) => {
      for (const line of headers.getSetCookie()) {
        const first = line.split(";")[0];
        const eq = first.indexOf("=");
        if (eq <= 0) continue;
        const name = first.slice(0, eq);
        const value = first.slice(eq + 1);
        if (!value || /;\s*max-age=0(?:;|$)/i.test(line)) map.delete(name);
        else map.set(name, decodeURIComponent(value));
      }
    },
  };
}

async function makeUser(label) {
  const email = "r09a-" + label + "-" + randomUUID() + "@example.com";
  const password = randomUUID() + "Aa1!";
  const created = ok(await admin.auth.admin.createUser({
    email, password, email_confirm: true,
  }), "Create fixture user " + label);
  const jar = cookieJar();
  const sdk = createServerClient(local, anon, {
    cookies: jar.cookies,
    auth: { autoRefreshToken: false },
  });
  const loggedIn = ok(await sdk.auth.signInWithPassword({ email, password }), "Sign in " + label);
  assert.equal(loggedIn.user.id, created.user.id, "Signed-in identity");
  assert.ok(jar.header(), "SSR session cookie is missing");
  const workspace = ok(await sdk.rpc("get_user_workspace_id"), "Provisioned workspace " + label);
  assert.ok(typeof workspace === "string" && workspace.length > 0, "Workspace missing");
  return { id: created.user.id, workspace, sdk, jar };
}

const listener = createServer();
listener.listen(0, "127.0.0.1");
await once(listener, "listening");
const port = listener.address().port;
await new Promise((resolveClose, reject) => listener.close(error => error ? reject(error) : resolveClose()));
const base = "http://127.0.0.1:" + port;
const server = spawn(process.execPath, [
  "node_modules/next/dist/bin/next", "start", "--hostname", "127.0.0.1", "--port", String(port),
], {
  env: { ...process.env, NEXT_PUBLIC_APP_URL: base, NEXT_TELEMETRY_DISABLED: "1" },
  stdio: ["ignore", "ignore", "ignore"],
});
const exited = once(server, "exit");

async function request(user, path, status, body, method = body === undefined ? "GET" : "POST") {
  const response = await requestWithinProxyQuota({
    path, method, expectedStatus: status,
    send: async () => {
      const headers = {};
      if (user) headers.cookie = user.jar.header();
      if (body !== undefined) headers["content-type"] = "application/json";
      const result = await fetch(base + path, {
        method, headers, redirect: "manual",
        ...(body === undefined ? {} : { body: JSON.stringify(body) }),
        signal: AbortSignal.timeout(15000),
      });
      user?.jar.accept(result.headers);
      return result;
    },
  });
  assert.equal(response.status, status, method + " " + path);
  assert.match(response.headers.get("cache-control") ?? "", /\bno-store\b/i, path + " cache control");
  if (response.headers.get("content-type")?.includes("application/json")) return response.json();
  await response.body?.cancel();
  return response;
}
function sameBytes(blob, expected) {
  return blob.arrayBuffer().then(bytes => assert.ok(Buffer.from(bytes).equals(expected), "Uploaded bytes differ"));
}

try {
  let ready = false;
  for (let i = 0; i < 60; i++) {
    if (server.exitCode !== null) throw new Error("Next.js exited before startup");
    try {
      const response = await fetch(base + "/", { signal: AbortSignal.timeout(3000) });
      ready = response.status === 200;
      await response.body?.cancel();
      if (ready) break;
    } catch {}
    await delay(250);
  }
  assert.ok(ready, "Next.js did not start");

  await request(null, "/api/projects", 401);
  await request(null, "/api/datasets", 401);
  const redirect = await request(null, "/projects", 307);
  assert.equal(new URL(redirect.headers.get("location"), base).pathname, "/login");
  pass("Anonymous API and protected-page rejection");

  const a = await makeUser("a");
  const b = await makeUser("b");
  assert.notEqual(a.id, b.id);
  assert.notEqual(a.workspace, b.workspace);
  await request(a, "/projects", 200);
  pass("Real Auth sign-in, SSR cookies, automatic distinct workspaces");

  const aProject = await request(a, "/api/projects", 201, { name: "R09A fixture A" });
  const bProject = await request(b, "/api/projects", 201, { name: "R09A fixture B" });
  for (const [user, project] of [[a, aProject], [b, bProject]]) {
    assert.equal(project.created_by, user.id);
    assert.equal(project.workspace_id, user.workspace);
  }
  await request(a, "/api/projects", 400, { name: "" });
  pass("Project creation and input validation");

  for (const [user, own, other] of [[a, aProject, bProject], [b, bProject, aProject]]) {
    const projects = await request(user, "/api/projects", 200);
    assert.ok(projects.some(p => p.id === own.id) && !projects.some(p => p.id === other.id));
    await request(user, "/api/projects/" + own.id, 200);
    await request(user, "/api/projects/" + other.id, 404);
    const hidden = ok(await user.sdk.from("projects").select("id").eq("id", other.id), "Direct project RLS");
    assert.equal(hidden.length, 0);
  }
  pass("Two-tenant project isolation through HTTP and PostgREST");

  const bucket = "datasets-raw";
  const path = a.id + "/" + aProject.id + "/r09a-" + randomUUID() + ".csv";
  const rawUri = "supabase://" + bucket + "/" + path;
  const bytes = Buffer.from("a,b,m,n,resistivity\n1,2,3,4,100\n", "utf8");
  const csv = () => new Blob([bytes], { type: "text/csv" });
  ok(await a.sdk.storage.from(bucket).upload(path, csv(), { contentType: "text/csv", upsert: false }), "Owner direct upload");
  await sameBytes(ok(await a.sdk.storage.from(bucket).download(path), "Owner direct download"), bytes);
  assert.ok((await b.sdk.storage.from(bucket).download(path)).error, "Foreign direct download was allowed");
  assert.ok((await b.sdk.storage.from(bucket).upload(path + ".csv", csv(), { contentType: "text/csv" })).error, "Foreign direct upload was allowed");
  pass("Raw Storage direct upload/download and cross-tenant rejection");

  const payload = { project_id: aProject.id, method: "ert", format: "csv", raw_uri: rawUri,
    metadata: { filename: path.split("/").at(-1), bucket, path, size_bytes: bytes.length } };
  await request(a, "/api/datasets", 400, { ...payload, method: "seismic" });
  await request(a, "/api/datasets", 400, { ...payload, format: "xlsx" });
  for (const workflow_name of ["qc_placeholder", "ert_ip_placeholder", "ert_inversion", "seismic_qc"]) {
    await request(a, "/api/runs", 400, { project_id: aProject.id, workflow_name, config: {} });
    assert.ok((await a.sdk.from("runs").insert({project_id:aProject.id,workflow_name})).error);
    assert.ok((await a.sdk.rpc("enqueue_workflow_run", {
      p_project_id:aProject.id,p_dataset_id:null,p_workflow_name:workflow_name,
      p_workflow_version:workflow_name+"@0.1.0",p_config:{},p_config_hash:"a".repeat(64),
    })).error);
  }
  assert.ok((await a.sdk.from("datasets").insert({...payload,method:"seismic"})).error);
  await request(a, "/api/ai/interpret-run", 403, {run_id:randomUUID()});
  await request(a, "/api/runs/download-zip", 403, {run_id:randomUUID()});
  await request(null, "/api/ai/interpret-run", 401, {});
  await request(null, "/api/runs/download-zip", 401, {});
  pass("R10A HTTP and direct SQL capability gates, AI and legacy ZIP disabled");
  // Rehearse staging's disabled gate against the actual web, API and direct
  // PostgREST RPC before any processing. The initial guard above pins this
  // script to an unlinked disposable CI stack; psql uses no hosted origin.
  function setDisposableGate(enabled) {
    const observed = execFileSync("psql", ["-X","-h","127.0.0.1","-p","54322","-U","postgres","-d","postgres","-v","ON_ERROR_STOP=1","-Atc",
      "update public.workflow_execution_gate set enabled=" + (enabled ? "true" : "false") + " where singleton returning enabled"], {
      env: {...process.env, PGPASSWORD:"postgres"}, encoding:"utf8"
    });
    assert.match(observed, enabled ? /^t\s*$/m : /^f\s*$/m);
  }
  let dataset;
  setDisposableGate(false);
  try {
    dataset = await request(a, "/api/datasets", 201, payload);
    const denied = await request(a, "/api/runs", 503, {
      project_id:aProject.id, dataset_id:dataset.id, workflow_name:"ert_qc", config:{dataset_id:dataset.id}
    });
    assert.match(denied.error,/Processing is not enabled/);
    const rpc = await a.sdk.rpc("enqueue_workflow_run", {
      p_project_id:aProject.id,p_dataset_id:dataset.id,p_workflow_name:"ert_qc",
      p_workflow_version:"ert_qc@0.1.0",p_config:{dataset_id:dataset.id},p_config_hash:"a".repeat(64),
    });
    assert.equal(rpc.error?.code,"55000");
    assert.equal((await a.sdk.from("runs").insert({project_id:aProject.id,dataset_id:dataset.id,workflow_name:"ert_qc"})).error?.code,"55000");
    assert.equal(ok(await admin.from("runs").select("id"),"Foundation runs").length,0);
    assert.equal(ok(await admin.from("jobs").select("id"),"Foundation jobs").length,0);
    assert.equal(ok(await admin.from("ingestions").select("id"),"Foundation ingestions").length,0);
    const page = await fetch(base + "/projects/" + aProject.id, {
      headers:{cookie:a.jar.header()},redirect:"manual",signal:AbortSignal.timeout(15000)
    });
    assert.equal(page.status,200);
    assert.match(await page.text(),/Processing is disabled while the worker is being qualified/);
    pass("R10D-A real dataset registration while API, direct RPC and inserts deny processing");
  } finally {
    setDisposableGate(true);
  }
  assert.equal(dataset.project_id, aProject.id);
  assert.equal(dataset.created_by, a.id);
  assert.equal(dataset.workspace_id, a.workspace);
  assert.equal(dataset.raw_uri, rawUri);
  const ownDatasets = await request(a, "/api/datasets", 200);
  assert.ok(ownDatasets.some(d => d.id === dataset.id));
  const projectDatasets = await request(a, "/api/projects/" + aProject.id + "/datasets", 200);
  assert.ok(projectDatasets.some(d => d.id === dataset.id));
  pass("Register and list uploaded raw dataset with exact ownership");

  const foreignDatasets = await request(b, "/api/datasets", 200);
  assert.ok(!foreignDatasets.some(d => d.id === dataset.id));
  assert.equal((await request(b, "/api/projects/" + aProject.id + "/datasets", 200)).length, 0);
  await request(a, "/api/datasets", 404, { ...payload, project_id: bProject.id });
  await request(b, "/api/datasets", 400, { ...payload, project_id: bProject.id });
  await request(a, "/api/datasets", 400, { ...payload, raw_uri: "" });
  await request(a, "/api/datasets", 400, { ...payload, raw_uri: rawUri.replace("datasets-raw", "datasets-norm") });
  await request(a, "/api/datasets", 400, { ...payload, project_id: "invalid-id" });
  pass("Dataset isolation and invalid registration rejection");

  const download = { bucket, path, expiresIn: 60 };
  const signed = await request(a, "/api/storage/signed-download", 200, download);
  assert.ok(typeof signed.signedUrl === "string", "Signed download URL missing");
  const signedUrl = new URL(signed.signedUrl);
  assert.equal(signedUrl.origin, local, "Signed download escaped isolated stack");
  assert.ok(signedUrl.pathname.startsWith("/storage/v1/"));
  const downloadResponse = await fetch(signedUrl, { redirect: "manual", signal: AbortSignal.timeout(15000) });
  assert.equal(downloadResponse.status, 200, "Signed download HTTP status");
  assert.ok(Buffer.from(await downloadResponse.arrayBuffer()).equals(bytes), "Signed download bytes differ");
  await request(b, "/api/storage/signed-download", 400, download);
  await request(null, "/api/storage/signed-download", 401, download);
  assert.ok((await b.sdk.storage.from(bucket).createSignedUrl(path, 60)).error, "Foreign SDK signing was allowed");
  await request(a, "/api/storage/signed-download", 404, { ...download, path: path + ".unknown" });
  await request(a, "/api/storage/signed-download", 400, { ...download, expiresIn: 0 });
  pass("Registered project-prefixed signed download, byte equality and denial cases");

  const signedPath = a.id + "/" + aProject.id + "/signed-" + randomUUID() + ".csv";
  const upload = { bucket, path: signedPath, contentType: "text/csv" };
  const uploadSigned = await request(a, "/api/storage/signed-upload", 200, upload);
  assert.ok(typeof uploadSigned.token === "string" && uploadSigned.token, "Signed upload token missing");
  ok(await a.sdk.storage.from(bucket).uploadToSignedUrl(signedPath, uploadSigned.token, csv(), { contentType: "text/csv" }), "Use signed upload");
  await sameBytes(ok(await a.sdk.storage.from(bucket).download(signedPath), "Read signed upload"), bytes);
  await request(b, "/api/storage/signed-upload", 400, upload);
  await request(a, "/api/storage/signed-upload", 403, { ...upload, bucket: "artifacts" });
  await request(a, "/api/storage/signed-upload", 403, { ...upload, bucket: "datasets-norm" });
  await request(a, "/api/storage/signed-upload", 400, { ...upload, path: signedPath + ".html" });
  pass("Raw signed upload round trip and worker-output bucket restrictions");

  console.log("R09A live integration groups passed:", passed);
  if (process.env.GEO_R09B_QA === "1") {
    assert.ok(process.env.GEO_R10A_WORKER_IMAGE, "Release worker image must be built before live CI");
    const { verifyErtWorkflow } = await import("./r09b-ert-workflow.mjs");
    await verifyErtWorkflow({ a, b, aProject, bProject, request, ok, admin });
    if (process.env.GEO_R10B_BROWSER_QA === "1") {
      // A fresh ordinary tenant avoids consuming the previous user's quota.
      const browserUser = await makeUser("workbench");
      const browserProject = await request(browserUser, "/api/projects", 201, {name:"R10B browser fixture"});
      const {verifyBrowserWorkbench} = await import("./r10b-browser-workbench.mjs");
      await verifyBrowserWorkbench({base,user:browserUser,other:b,project:browserProject,request});
    }
    if (process.env.GEO_R10C2_QA === "1") {
      const {verifyOperationalReadiness} = await import("./r10c2-operational.mjs");
      await verifyOperationalReadiness({makeUser,request,ok,admin});
    }
  }
} finally {
  if (server.exitCode === null && server.signalCode === null) server.kill();
  await exited;
}
