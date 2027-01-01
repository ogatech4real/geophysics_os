import { zipSync, strToU8 } from "fflate";
import { EXPORT_SCHEMA, MAX_EXPORT_BYTES, MAX_EXPORT_FILE_BYTES } from "./manifest.ts";
import type { ExportDescriptor, ExportFile, ExportLocation } from "./manifest.ts";

export async function fetchExportDescriptor(runId: string, signal?: AbortSignal): Promise<ExportDescriptor> {
  const res = await fetch("/api/runs/export-manifest?run_id=" + encodeURIComponent(runId), {cache:"no-store", signal});
  if (!res.ok) throw new Error("No complete committed publication is available for export.");
  const descriptor: ExportDescriptor = await res.json();
  if (descriptor.manifest?.schema !== EXPORT_SCHEMA || descriptor.manifest.run_id !== runId)
    throw new Error("Unexpected export manifest.");
  return descriptor;
}

// Read bounded streams rather than trusting Content-Length or buffering arbitrary objects.
export async function verifiedBytes(response: Response, file: ExportFile, budget: number): Promise<Uint8Array<ArrayBuffer>> {
  if (!response.ok || !response.body) throw new Error("A committed file could not be downloaded.");
  const limit = Math.min(budget, MAX_EXPORT_FILE_BYTES, file.size_bytes ?? MAX_EXPORT_FILE_BYTES);
  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let length = 0;
  try {
    while (true) {
      const {done,value} = await reader.read();
      if (done) break;
      length += value.byteLength;
      if (length > limit) throw new Error("Committed file exceeds allowed export size.");
      chunks.push(value);
    }
  } finally {
    await reader.cancel().catch(()=>{});
    reader.releaseLock();
  }
  if (!length || (file.size_bytes !== null && length !== file.size_bytes)) throw new Error("Committed file length mismatch.");
  const bytes = new Uint8Array(length);
  let pos = 0;
  for (const chunk of chunks) { bytes.set(chunk,pos); pos += chunk.byteLength; }
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),b=>b.toString(16).padStart(2,"0")).join("");
  if (hash !== file.sha256) throw new Error("Committed file SHA-256 mismatch. No export was created.");
  return bytes;
}

export async function fetchVerifiedFile(file: ExportFile, location: ExportLocation, budget: number, signal?: AbortSignal) {
  if (file.name !== location.name) throw new Error("Export location mismatch.");
  const signed = await fetch("/api/storage/signed-download",{
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({bucket:location.bucket,path:location.path,expiresIn:120}),
    cache:"no-store",signal,
  });
  if (!signed.ok) throw new Error("A committed file is unavailable.");
  const {signedUrl} = await signed.json();
  const url = new URL(signedUrl);
  const allowed = new URL(process.env.NEXT_PUBLIC_SUPABASE_URL!);
  if (url.origin !== allowed.origin || !url.pathname.startsWith("/storage/v1/"))
    throw new Error("Unexpected storage origin.");
  const response = await fetch(url,{cache:"no-store",credentials:"omit",redirect:"error",referrerPolicy:"no-referrer",signal});
  return verifiedBytes(response,file,budget);
}

export async function createVerifiedArchive(descriptor: ExportDescriptor,
  download: typeof fetchVerifiedFile = fetchVerifiedFile,
  progress: (done:number,total:number)=>void = ()=>{}, signal?: AbortSignal) {
  const {manifest,locations} = descriptor;
  if (manifest.schema !== EXPORT_SCHEMA || manifest.field_inversion_qualified !== false ||
      manifest.scientific_scope !== "ert_qc_only" || manifest.files.length < 3 ||
      manifest.files.length > 102 || locations.length !== manifest.files.length)
    throw new Error("Invalid export manifest.");
  for (const role of ["raw_input","normalized_dataset","qc_summary"]) {
    if (manifest.files.filter(f=>f.role===role).length !== 1) throw new Error("Required export entry is missing or duplicated.");
  }
  const entries: Record<string, Uint8Array> = Object.create(null);
  let remaining = MAX_EXPORT_BYTES;
  const verifiedFiles: ExportFile[] = [];
  for (const file of manifest.files) {
    const expectedName = file.role === "raw_input" ? (manifest.input_format === "ert-observation-package/v1" ? "input/raw.json" : "input/raw.csv")
      : file.role === "normalized_dataset" ? "data/normalized.json" : file.role === "qc_summary" ? "qc/qc_summary.json" : null;
    if ((expectedName !== null && file.name !== expectedName) ||
        (expectedName === null && (file.role !== "qc_plot" || !file.name.startsWith("qc/plots/"))) ||
        (file.size_bytes === null ? file.role !== "normalized_dataset" : !Number.isSafeInteger(file.size_bytes) || file.size_bytes <= 0 || file.size_bytes > MAX_EXPORT_FILE_BYTES) ||
        !/^(input\/raw\.(csv|json)|data\/normalized\.json|qc\/qc_summary\.json|qc\/plots\/qc_plot_[A-Za-z0-9_-]+\.png)$/.test(file.name) ||
        entries[file.name] || !/^[a-f0-9]{64}$/.test(file.sha256)) throw new Error("Invalid export file entry.");
    const matches = locations.filter(location=>location.name===file.name);
    if (matches.length !== 1) throw new Error("Missing unique export location.");
    if (file.size_bytes !== null && file.size_bytes > remaining) throw new Error("Export exceeds size limit.");
    const bytes = await download(file,matches[0],remaining,signal);
    remaining -= bytes.byteLength;
    if (remaining < 0) throw new Error("Export exceeds size limit.");
    entries[file.name] = bytes;
    verifiedFiles.push({...file,size_bytes:bytes.byteLength});
    progress(verifiedFiles.length,manifest.files.length);
  }
  // The portable manifest contains no signing URLs or transport credentials.
  // Fixed ZIP timestamp and stable manifest order make repeated exports reproducible.
  const manifestBytes = strToU8(JSON.stringify({...manifest,files:verifiedFiles},null,2)+"\n");
  if (manifestBytes.byteLength > 1024*1024) throw new Error("Export manifest exceeds size limit.");
  entries["manifest.json"] = manifestBytes;
  return zipSync(entries,{level:0,mtime:new Date(1980,0,1)});
}
