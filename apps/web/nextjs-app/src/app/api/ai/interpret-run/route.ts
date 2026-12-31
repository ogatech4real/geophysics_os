import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { InterpretationOutputSchema, InterpretationArtifactSchema } from "@/lib/contracts";
import { z } from "zod";
import { requireTrustTier } from "@/lib/auth/require-auth";
import { checkUsageLimit, incrementUsage } from "@/lib/usage/check-limits";

export async function POST(req: Request) {
  const supabase = await supabaseServer();

  try {
    // Use trust tier gate (account age + usage limits), not email verification
    const user = await requireTrustTier(supabase, 10); // Require 10 min account age

    // Check usage limit before proceeding
    const { allowed, remaining } = await checkUsageLimit(
      supabase,
      user.id,
      "ai_requests",
      1
    );

    if (!allowed) {
      return NextResponse.json(
        { error: "Daily AI request limit exceeded", remaining },
        { status: 429 }
      );
    }

  const apiKey = process.env.OPENAI_API_KEY;
  if (!apiKey) return NextResponse.json({ error: "OPENAI_API_KEY not set" }, { status: 500 });

    const body = await req.json().catch(() => ({}));
    const run_id = String(body.run_id || "");
    if (!run_id) {
      return NextResponse.json({ error: "run_id is required" }, { status: 400 });
    }

    // RLS-protected query: if user doesn't own, returns null
    const { data: run, error: runErr } = await supabase
      .from("runs")
      .select("*")
      .eq("id", run_id)
      .single();

    if (runErr || !run) {
      // Return 404 to avoid resource enumeration
      return NextResponse.json({ error: "Run not found" }, { status: 404 });
    }

  const { data: artifacts, error: aErr } = await supabase
    .from("artifacts")
    .select("*")
    .eq("run_id", run_id)
    .order("created_at", { ascending: false });

  if (aErr) return NextResponse.json({ error: aErr.message }, { status: 500 });

  const qc = (artifacts ?? []).find((a: any) => a.type === "qc_summary" && a.bucket && a.path);
  if (!qc) return NextResponse.json({ error: "qc_summary artifact not available yet" }, { status: 400 });

  const { data: signed, error: sErr } = await supabase.storage.from(qc.bucket).createSignedUrl(qc.path, 120);
  if (sErr) return NextResponse.json({ error: sErr.message }, { status: 500 });

  const qcText = await fetch(signed.signedUrl).then((r) => r.text());
  const qcJson = safeJson(qcText);

  // Compute QC artifact hash for provenance
  const qcHash = await computeArtifactHash(qc.bucket, qc.path, supabase);
  
  // Build prompt with versioning
  const promptVersion = "1.0.0";  // Increment when prompt template changes
  const modelId = "gpt-4o-mini";  // Exact model identifier
  const prompt = buildPrompt(run, qcJson, promptVersion);

  let llmJson;
  try {
    llmJson = await callOpenAIJson(apiKey, prompt, modelId);
    
    // Validate interpretation output schema
    const validatedInterpretation = InterpretationOutputSchema.parse(llmJson);
    
    // Create full artifact with versioning
    const out = {
      type: "interpretation" as const,
      generated_at: new Date().toISOString(),
      run_id,
      source_qc_artifact_id: qc.id,
      interpretation: validatedInterpretation,
      prompt_version: promptVersion,
      model_id: modelId,
      input_artifact_sha256: qcHash,
      workflow_name: run.workflow_name || undefined,
      workflow_version: run.workflow_version || undefined,
      engine_version: run.engine_version || undefined,
    };
    
    // Validate full artifact schema
    const validatedArtifact = InterpretationArtifactSchema.parse(out);
    
    const bytes = new TextEncoder().encode(JSON.stringify(validatedArtifact, null, 2));
    const bucket = "artifacts";
    const path = `${user.id}/${run_id}/interpretation/interpretation.json`;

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
        metadata: { 
          content_type: "application/json", 
          bytes: bytes.length, 
          source_qc_artifact_id: qc.id,
          prompt_version: promptVersion,
          model_id: modelId,
          input_artifact_sha256: qcHash,
        },
      })
      .select("*")
      .single();

    if (insErr) return NextResponse.json({ error: insErr.message }, { status: 500 });

    // Increment usage after successful call
    await incrementUsage(supabase, user.id, "ai_requests", 1);
    // TODO: Track tokens if available from OpenAI response

    return NextResponse.json({ interpretation_artifact: inserted }, { status: 201 });
    
  } catch (error) {
    // Schema validation failed or OpenAI call failed
    if (error instanceof z.ZodError) {
      // Store interpretation_error artifact
      const errorArtifact = {
        type: "interpretation_error",
        generated_at: new Date().toISOString(),
        run_id,
        source_qc_artifact_id: qc.id,
        error: {
          type: "schema_validation_error",
          message: "Interpretation output did not match expected schema",
          details: error.errors,
        },
        prompt_version: promptVersion,
        model_id: modelId,
        input_artifact_sha256: qcHash,
      };
      
      const errorBytes = new TextEncoder().encode(JSON.stringify(errorArtifact, null, 2));
      const errorPath = `${user.id}/${run_id}/interpretation/interpretation_error.json`;
      
      await supabase.storage.from("artifacts").upload(errorPath, errorBytes, {
        upsert: true,
        contentType: "application/json",
      });
      
      return NextResponse.json(
        { error: "Interpretation schema validation failed", details: error.errors },
        { status: 400 }
      );
    }
    
    // Other errors (OpenAI API failure, etc.)
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Interpretation generation failed" },
      { status: 500 }
    );
  }
  } catch (error) {
    // Handle trust tier errors
    if (error instanceof Error && error.message.includes("Account must be at least")) {
      return NextResponse.json({ error: error.message }, { status: 403 });
    }
    
    // Handle unauthorized
    if (error instanceof Error && error.message === "Unauthorized") {
      return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
    }
    
    // Handle other errors
    console.error("AI interpretation error:", error);
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Internal server error" },
      { status: 500 }
    );
  }
}

async function computeArtifactHash(bucket: string, path: string, supabase: any): Promise<string> {
  try {
    const { data, error } = await supabase.storage.from(bucket).download(path);
    if (error || !data) return "";
    
    const arrayBuffer = await data.arrayBuffer();
    const buffer = Buffer.from(arrayBuffer);
    const crypto = await import("crypto");
    return crypto.createHash("sha256").update(buffer).digest("hex");
  } catch {
    return "";
  }
}

function safeJson(txt: string) {
  try { return JSON.parse(txt); } catch { return { raw: txt }; }
}

function buildPrompt(run: any, qc: any, promptVersion: string) {
  // Deterministic prompt template (versioned)
  // Increment promptVersion when template changes
  if (promptVersion === "1.0.0") {
    return `
You are a geophysics QA/QC and interpretation assistant.

Workflow: ${run.workflow_name}
Run status: ${run.status}

QC summary JSON:
${JSON.stringify(qc, null, 2)}

Return ONLY valid JSON with keys:
- summary: string (brief interpretation summary)
- key_findings: string[] (list of key findings from QC)
- qc_flags: string[] (list of QC flags/issues identified)
- recommended_next_steps: string[] (actionable recommendations)

Do not invent metrics. Base claims only on the QC summary.
`.trim();
  }
  
  // Future versions can have different templates
  throw new Error(`Unknown prompt version: ${promptVersion}`);
}

async function callOpenAIJson(apiKey: string, prompt: string, modelId: string) {
  const r = await fetch("https://api.openai.com/v1/chat/completions", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      model: modelId,  // Use exact model ID for reproducibility
      messages: [
        { role: "system", content: "Return ONLY JSON. No markdown." },
        { role: "user", content: prompt },
      ],
      response_format: { type: "json_object" },
      temperature: 0.2,  // Low temperature for deterministic outputs
    }),
  });

  if (!r.ok) {
    const errorText = await r.text();
    throw new Error(`OpenAI API error: ${errorText}`);
  }
  
  const data = await r.json();
  const content = data?.choices?.[0]?.message?.content;
  if (!content) {
    throw new Error("Empty response from OpenAI");
  }
  
  try {
    return JSON.parse(content);
  } catch (parseError) {
    throw new Error(`Failed to parse OpenAI response as JSON: ${parseError}`);
  }
}
