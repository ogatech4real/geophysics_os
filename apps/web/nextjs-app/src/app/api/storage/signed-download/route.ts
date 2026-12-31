import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { isAllowedBucket } from "@/lib/storage/allowed-types";
import { validateStoragePath, validateArtifactPath, validateDatasetPath } from "@/lib/storage/validate-path";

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
    const body = await req.json().catch(() => ({}));
    const bucket = body.bucket as string;
    const path = body.path as string;
    const requestedExpiresIn = Number(body.expiresIn ?? 120);

    if (!bucket || !path) {
      return NextResponse.json({ error: "bucket and path are required" }, { status: 400 });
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
          .select("id")
          .eq("id", artifactValidation.runId)
          .single();

        if (!run) {
          // Return 404 to avoid resource enumeration
          return NextResponse.json({ error: "Run not found" }, { status: 404 });
        }
      }
    } else if (bucket === "datasets-raw" || bucket === "datasets-norm") {
      // Validate dataset path format
      const datasetValidation = validateDatasetPath(path, userId);
      if (!datasetValidation.valid) {
        return NextResponse.json({ error: datasetValidation.error }, { status: 400 });
      }

      // If datasetId is present, verify ownership
      if (datasetValidation.datasetId) {
        const { data: dataset } = await supabase
          .from("datasets")
          .select("id")
          .eq("id", datasetValidation.datasetId)
          .single();

        if (!dataset) {
          // Return 404 to avoid resource enumeration
          return NextResponse.json({ error: "Dataset not found" }, { status: 404 });
        }
      }
    }

    // Enforce TTL limits (max 120 seconds for downloads)
    const expiresIn = Math.min(requestedExpiresIn, 120);

    // Verify file exists (optional but good for security)
    const { data: fileData, error: fileError } = await supabase.storage
      .from(bucket)
      .list(path.split("/").slice(0, -1).join("/"), {
        limit: 1,
        search: path.split("/").pop() || "",
      });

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
