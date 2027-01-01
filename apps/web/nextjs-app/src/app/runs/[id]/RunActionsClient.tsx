"use client";

import { useEffect, useState } from "react";
import { NeonCard } from "@/components/NeonCard";
import { createVerifiedArchive, fetchExportDescriptor, fetchVerifiedFile } from "@/lib/export/browser-export";
import { MAX_EXPORT_FILE_BYTES, type ExportDescriptor } from "@/lib/export/manifest";

type Summary = {
  metrics?: {measurement_count?:number; valid_resistivity_count?:number; resistivity_stats?:{mean?:number}};
  flags?: {code?:string; severity?:string; message?:string}[];
  recommendations?: string[];
};

export function RunActionsClient({runId,eligible}:{runId:string;eligible:boolean}) {
  const [descriptor,setDescriptor]=useState<ExportDescriptor|null>(null);
  const [summary,setSummary]=useState<Summary|null>(null);
  const [error,setError]=useState<string|null>(null);
  const [busy,setBusy]=useState(false);
  const [progress,setProgress]=useState("");
  const [refresh,setRefresh]=useState(0);

  useEffect(()=>{
    if (!eligible) return;
    const controller = new AbortController();
    async function read() {
      try {
        const next = await fetchExportDescriptor(runId,controller.signal);
        const file = next.manifest.files.find(f=>f.role==="qc_summary");
        const loc = next.locations.find(f=>f.name===file?.name);
        if (!file || !loc) throw new Error("QC summary is missing.");
        const bytes = await fetchVerifiedFile(file,loc,MAX_EXPORT_FILE_BYTES,controller.signal);
        if (controller.signal.aborted) return;
        setSummary(JSON.parse(new TextDecoder().decode(bytes)));
        setDescriptor(next);
        setError(null);
      } catch(e) {
        if (!controller.signal.aborted) {
          setDescriptor(null);
          setSummary(null);
          setError(e instanceof Error ? e.message : "Could not verify publication.");
        }
      }
    }
    void read();
    return ()=>controller.abort();
  },[runId,eligible,refresh]);

  async function download() {
    if (!descriptor || busy) return;
    setBusy(true);setError(null);setProgress("Verifying published files…");
    try {
      // Re-authorize the run and each file for this export. A missing or
      // modified object fails closed, so no partial bundle is downloaded.
      const next=await fetchExportDescriptor(runId,AbortSignal.timeout(15000));
      const archive=await createVerifiedArchive(next,undefined,(done,total)=>setProgress(`Verified ${done} of ${total} files`),AbortSignal.timeout(180000));
      const url=URL.createObjectURL(new Blob([archive],{type:"application/zip"}));
      const link=document.createElement("a");
      link.href=url;link.download=`geophysics-ert-qc-${runId}.zip`;
      document.body.appendChild(link);link.click();link.remove();
      window.setTimeout(()=>URL.revokeObjectURL(url),1000);
      setProgress("Verified bundle downloaded.");
    } catch(e) {
      setError(e instanceof Error?e.message:"Export failed.");
      setProgress("");
    } finally {setBusy(false);}
  }

  if (!eligible) return <NeonCard title="Results availability">
    <p className="text-sm text-white/70">Verified bundle export becomes available only after a successful committed ERT QC publication.</p>
  </NeonCard>;

  return <NeonCard title="QC results and export">
    {summary ? <>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
        {[
          ["Measurements",summary.metrics?.measurement_count],
          ["Valid resistivity",summary.metrics?.valid_resistivity_count],
          ["Mean apparent resistivity (Ω·m)",summary.metrics?.resistivity_stats?.mean],
        ].map(([label,value])=><div key={label} className="rounded-lg border border-white/10 bg-white/5 p-3">
          <div className="text-xs text-white/60">{label}</div>
          <div className="mt-1 text-xl font-semibold">{typeof value==="number"&&Number.isFinite(value)?Number(value.toPrecision(6)):"Not reported"}</div>
        </div>)}
      </div>
      <div className="mt-4 text-sm text-white/80" data-testid="qc-summary-verified">Committed QC summary — SHA-256 verified</div>
      <div className="mt-3 text-sm text-white/70">
        {Array.isArray(summary.flags) ? <><p>QC flags: {summary.flags.length}</p><ul className="mt-1 list-disc pl-5">
          {summary.flags.slice(0,10).map((flag,i)=><li key={i}>{flag.severity}: {flag.message}</li>)}
        </ul>{summary.flags.length>10&&<p>All flags are included in the QC summary file.</p>}</> : "QC flags not reported."}
      </div>
    </> : <p className="text-sm text-white/70" role="status">{error?"Publication verification failed.":"Verifying committed QC summary…"}</p>}
    <div className="mt-4 flex flex-wrap items-center gap-3">
      <button disabled={!descriptor||busy} onClick={download} className="rounded-xl border border-cyan-400/30 bg-cyan-400/10 px-4 py-2 text-sm hover:bg-cyan-400/20 disabled:opacity-50">
        {busy?"Verifying files…":"Download verified QC bundle"}
      </button>
      {error&&!busy&&<button onClick={()=>setRefresh(v=>v+1)} className="text-sm underline">Retry verification</button>}
    </div>
    <p className="mt-2 text-xs text-white/60">ZIP includes the verified input snapshot, normalized data, QC summary, published plots and versioned provenance manifest. Maximum file 32 MiB; total data 64 MiB. Field inversion and AI interpretation are not enabled.</p>
    {progress&&<p role="status" className="mt-2 text-sm text-emerald-300">{progress}</p>}
    {error&&<p role="alert" className="mt-2 text-sm text-red-300">{error}</p>}
  </NeonCard>;
}
