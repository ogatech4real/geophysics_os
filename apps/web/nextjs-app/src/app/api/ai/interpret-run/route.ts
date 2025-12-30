import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";

type InterpretResponse = {
  summary: string;
  key_findings: string[];
  qc_flags: string[];
  recommended_next_steps: string[];
};

export async function POST(req: Request) {
  const supabase = supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const body = await req.json().catch(() => ({}));
  const run_id = String(body.run_id || "");
  if (!run_id) return NextResponse.json({ error: "run_id is required" }, { status: 400 });

  // Load run
  const { data: run, error: runErr } = await supabase.from("runs").select("*").eq("id", run_id).single();
  if (runErr) return NextResponse.json({ error: runErr.message }, { status: 500 });

  // Load artifacts (prefer qc_summary json if present)
  const { data: artifacts, error: aErr } = await supabase
    .from("artifacts")
    .select("*")
    .eq("run_id", run_id)
    .order("created_at", { ascending: false });

  if (aErr) return NextResponse.json({ error: aErr.message }, { status: 500 });

  const qc = (artifacts ?? []).find((a: any) => a.type === "qc_summary" && a.bucket && a.path);
  if (!qc) {
    return NextResponse.json(
      { error: "No qc_summary artifact available yet for this run." },
      { status: 400 }
    );
  }

  // Read qc artifact JSON via signed URL (server-side)
  const { data: signed, error: sErr } = await supabase.storage.from(qc.bucket).createSignedUrl(qc.path, 120);
  if (sErr) return NextResponse.json({ error: sErr.message }, { status: 500 });

  const qcText = await fetch(signed.signedUrl).then((r) => r.text());
  const qcJson = safeJson(qcText);

  // Call OpenAI (server-side). Do NOT expose key to browser.
  const apiKey = process.env.OPENAI_API_KEY;
  if (!apiKey) return NextResponse.json({ error: "OPENAI_API_KEY is not set" }, { status: 500 });

  const prompt = buildPrompt({ run, qc: qcJson });

  const llm = await callOpenAIJson(apiKey, prompt);

  // Store interpretation back to Storage as an artifact
  const out = {
    run_id,
    generated_at: new Date().toISOString(),
    model: llm.model,
    interpretation: llm.data,
    sources: {
      qc_artifact_id: qc.id,
      qc_bucket: qc.bucket,
      qc_path: qc.path,
    },
  };

  const bytes = new TextEncoder().encode(JSON.stringify(out, null, 2));
  const bucket = "artifacts";
  const path = `${authData.user.id}/${run_id}/interpretation/interpretation.json`;

  const up = await supabase.storage.from(bucket).upload(path, bytes, {
    upsert: true,
    contentType: "application/json",
  });
  if (up.error) return NextResponse.json({ error: up.error.message }, { status: 500 });

  const { data: inserted, error: insErr } = await supabase
    .from("artifacts")
    .insert({
      run_id,
      type: "interpretation",
      uri: `supabase://${bucket}/${path}`,
      bucket,
      path,
      metadata: { content_type: "application/json", bytes: bytes.length, source_qc_artifact_id: qc.id },
    })
    .select("*")
    .single();

  if (insErr) return NextResponse.json({ error: insErr.message }, { status: 500 });

  return NextResponse.json({ interpretation_artifact: inserted }, { status: 201 });
}

function safeJson(txt: string) {
  try { return JSON.parse(txt); } catch { return { raw: txt }; }
}

function buildPrompt({ run, qc }: any) {
  return `
You are a geophysics QA/QC and interpretation assistant.

Context:
- workflow_name: ${run.workflow_name}
- run_status: ${run.status}

QC summary JSON:
${JSON.stringify(qc, null, 2)}

Return a STRICT JSON object with keys:
- summary (string)
- key_findings (string[])
- qc_flags (string[])
- recommended_next_steps (string[])

Be technically correct, avoid hallucinations, and only infer what is supported by QC summary.
`.trim();
}

async function callOpenAIJson(apiKey: string, prompt: string): Promise<{ model: string; data: InterpretResponse }> {
  // Using Chat Completions JSON mode for a strict JSON object response. :contentReference[oaicite:4]{index=4}
  const r = await fetch("https://api.openai.com/v1/chat/completions", {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      model: "gpt-4o-mini",
      messages: [
        { role: "system", content: "Return ONLY valid JSON. No markdown." },
        { role: "user", content: prompt },
      ],
      response_format: { type: "json_object" },
      temperature: 0.2,
    }),
  });

  if (!r.ok) {
    const t = await r.text();
    throw new Error(`OpenAI error: ${t}`);
  }

  const json = await r.json();
  const content = json?.choices?.[0]?.message?.content;
  const parsed = JSON.parse(content);
  return { model: json.model, data: parsed };
}
