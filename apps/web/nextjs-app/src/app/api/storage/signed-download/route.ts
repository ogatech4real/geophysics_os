import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { isAllowedBucket } from "@/lib/storage/allowed-types";
import { validateStoragePath, validateArtifactPath } from "@/lib/storage/validate-path";

/**
 * Storage hardening: Signed download URL generation
 * - Bucket allowlist enforcement
 * - Path validation and ownership verification
 * - TTL limits (120 seconds for downloads)
 */
export async function POST(req: Request) {
  const supabase = await supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const userId = authData.user.id;

  try {
    const body = await req.json().catch(() => null);
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      return NextResponse.json({ error: "Invalid request body" }, { status: 400 });
    }
    const { bucket, path } = body;
    const requestedExpiresIn = body.expiresIn ?? 120;

    if (typeof bucket !== "string" || !bucket || typeof path !== "string" || !path) {
      return NextResponse.json({ error: "bucket and path are required" }, { status: 400 });
    }

    if (typeof requestedExpiresIn !== "number" || !Number.isSafeInteger(requestedExpiresIn) || requestedExpiresIn <= 0) {
      return NextResponse.json({ error: "expiresIn must be a positive integer" }, { status: 400 });
    }

    // CRITICAL: Enforce bucket allowlist
    if (!isAllowedBucket(bucket)) {
      return NextResponse.json({ error: "Invalid bucket" }, { status: 400 });
    }

    // Validate path format
    const pathValidation = validateStoragePath(path, userId);
    if (!pathValidation.valid) {
      return NextResponse.json({ error: pathValidation.error }, { status: 400 });
    }

    // Enforce prefix scheme and verify ownership
    if (bucket === "artifacts") {
      const artifactValidation = validateArtifactPath(path, userId);
      if (!artifactValidation.valid) {
        return NextResponse.json({ error: artifactValidation.error }, { status: 400 });
      }

      // Verify user owns the run (RLS check)
      if (artifactValidation.runId) {
        const { data: run } = await supabase
          .from("runs")
          .select("id,status")
          .eq("id", artifactValidation.runId)
          .single();

        if (!run || run.status !== "succeeded") {
          // Return 404 to avoid resource enumeration
          return NextResponse.json({ error: "Run not found" }, { status: 404 });
        }
      }
      // A staged object is not a published artifact. Require the exact
      // registered location, not merely a run-owned path.
      const { data: artifact, error: artifactError } = await supabase
        .from("artifacts")
        .select("id")
        .eq("run_id", artifactValidation.runId!)
        .eq("bucket", "artifacts")
        .eq("path", path)
        .limit(1)
        .maybeSingle();
      if (artifactError) {
        return NextResponse.json({ error: "Artifact lookup failed" }, { status: 500 });
      }
      if (!artifact) {
        return NextResponse.json({ error: "Artifact not found" }, { status: 404 });
      }
    } else if (bucket === "datasets-input") {
      const { data: revision, error: revisionError } = await supabase
        .from("dataset_input_revisions").select("dataset_id")
        .eq("snapshot_uri", `supabase://datasets-input/${path}`).maybeSingle();
      if (revisionError) return NextResponse.json({ error: "Input revision lookup failed" }, { status: 500 });
      if (!revision) return NextResponse.json({ error: "Input revision not found" }, { status: 404 });
    } else if (bucket === "datasets-raw" || bucket === "datasets-norm") {
      const uri = `supabase://${bucket}/${path}`;
      // Historical attempt-scoped normalized objects remain readable through
      // their exact committed revision, using the caller's RLS-scoped client.
      // Legacy current pointers retain their original access contract.
      let registered = false;
      if (bucket === "datasets-norm") {
        const { data: revision, error: revisionError } = await supabase
          .from("dataset_qc_revisions")
          .select("run_id")
          .eq("normalized_uri", uri)
          .maybeSingle();

        if (revisionError) {
          return NextResponse.json({ error: "Dataset revision lookup failed" }, { status: 500 });
        }
        registered = revision !== null;
      }
      if (!registered) {
        const column = bucket === "datasets-raw" ? "raw_uri" : "normalized_uri";
        const { data: dataset, error: lookupError } = await supabase
          .from("datasets")
          .select("id")
          .eq(column, uri)
          .limit(1)
          .maybeSingle();

        if (lookupError) {
          return NextResponse.json({ error: "Dataset lookup failed" }, { status: 500 });
        }
        if (!dataset) {
          return NextResponse.json({ error: "Dataset not found" }, { status: 404 });
        }
      }
    }

    // Enforce TTL limits (max 120 seconds for downloads)
    const expiresIn = Math.min(requestedExpiresIn, 120);

    // Create signed URL
    const { data, error } = await supabase.storage.from(bucket).createSignedUrl(path, expiresIn);
    if (error) {
      return NextResponse.json({ error: error.message }, { status: 500 });
    }

    return NextResponse.json(data);
  } catch (error) {
    console.error("Storage download error:", error);
    return NextResponse.json({ error: "Internal server error" }, { status: 500 });
  }
}
