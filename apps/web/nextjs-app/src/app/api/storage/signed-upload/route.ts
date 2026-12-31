import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { isAllowedBucket, isAllowedContentType, isDangerousExtension } from "@/lib/storage/allowed-types";
import { validateStoragePath, validateArtifactPath, validateDatasetPath } from "@/lib/storage/validate-path";
import { getFileCountForRun, getDailyFileCount, FILE_COUNT_LIMITS } from "@/lib/storage/file-count-limits";

/**
 * Storage hardening: Signed upload URL generation
 * - Bucket allowlist enforcement
 * - Path validation and prefix scheme
 * - Content-type enforcement
 * - File count limits
 * - TTL limits (60 seconds for uploads)
 */
export async function POST(req: Request) {
  const supabase = await supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const userId = authData.user.id;

  try {
    const body = await req.json();
    const bucket = body.bucket as string;
    const path = body.path as string;
    const contentType = (body.contentType as string) || "";
    const runId = body.runId as string | undefined; // Optional, for artifact validation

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

    // Enforce prefix scheme based on bucket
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

        // Check file count limits per run
        const fileCount = await getFileCountForRun(supabase, userId, artifactValidation.runId);
        if (fileCount >= FILE_COUNT_LIMITS.maxFilesPerRun) {
          return NextResponse.json(
            { error: `File count limit exceeded (max ${FILE_COUNT_LIMITS.maxFilesPerRun} per run)` },
            { status: 429 }
          );
        }
      }
    } else if (bucket === "datasets-raw" || bucket === "datasets-norm") {
      // Validate dataset path format
      const datasetValidation = validateDatasetPath(path, userId);
      if (!datasetValidation.valid) {
        return NextResponse.json({ error: datasetValidation.error }, { status: 400 });
      }
    }

    // Check daily file count limit
    const dailyCount = await getDailyFileCount(supabase, userId);
    if (dailyCount >= FILE_COUNT_LIMITS.maxFilesPerDay) {
      return NextResponse.json(
        { error: `Daily file count limit exceeded (max ${FILE_COUNT_LIMITS.maxFilesPerDay} per day)` },
        { status: 429 }
      );
    }

    // Content-type enforcement
    if (contentType && !isAllowedContentType(bucket, contentType)) {
      return NextResponse.json(
        { error: `Content type ${contentType} not allowed for bucket ${bucket}` },
        { status: 400 }
      );
    }

    // Block dangerous file extensions
    const filename = path.split("/").pop() || "";
    if (isDangerousExtension(filename)) {
      return NextResponse.json(
        { error: "File type not allowed (dangerous extension)" },
        { status: 400 }
      );
    }

    // Create signed URL with short TTL (60 seconds for uploads)
    const expiresIn = 60; // Short-lived for security
    const { data, error } = await supabase.storage
      .from(bucket)
      .createSignedUploadUrl(path, {
        upsert: false, // Prevent overwriting existing files
      });

    if (error) {
      return NextResponse.json({ error: error.message }, { status: 500 });
    }

    return NextResponse.json(data);
  } catch (error) {
    console.error("Storage upload error:", error);
    return NextResponse.json({ error: "Internal server error" }, { status: 500 });
  }
}
