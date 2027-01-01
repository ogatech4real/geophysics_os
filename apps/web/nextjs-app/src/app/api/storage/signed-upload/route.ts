import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { isAllowedBucket, isAllowedContentType, isDangerousExtension } from "@/lib/storage/allowed-types";
import { validateStoragePath } from "@/lib/storage/validate-path";
import { getDailyFileCount, FILE_COUNT_LIMITS } from "@/lib/storage/file-count-limits";

/**
 * Storage hardening: Signed upload URL generation
 * - Bucket allowlist enforcement
 * - Path validation and prefix scheme
 * - Content-type enforcement
 * - File count limits
 * - Only raw dataset uploads; signed upload lifetime is set by Supabase Storage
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
    const contentType = body.contentType ?? "";

    if (typeof bucket !== "string" || !bucket || typeof path !== "string" || !path || typeof contentType !== "string") {
      return NextResponse.json({ error: "bucket and path are required" }, { status: 400 });
    }

    // CRITICAL: Enforce bucket allowlist
    if (!isAllowedBucket(bucket)) {
      return NextResponse.json({ error: "Invalid bucket" }, { status: 400 });
    }

    // Match the database storage contract: generated artifacts and normalized
    // datasets are written by trusted workers, not browser sessions.
    if (bucket !== "datasets-raw") {
      return NextResponse.json({ error: "Bucket is reserved for worker output" }, { status: 403 });
    }

    // Validate path format
    const pathValidation = validateStoragePath(path, userId);
    if (!pathValidation.valid) {
      return NextResponse.json({ error: pathValidation.error }, { status: 400 });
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
    if (isDangerousExtension(filename) || !/\.(csv|json)$/i.test(filename)) {
      return NextResponse.json(
        { error: "Only CSV and native observation JSON uploads are enabled" },
        { status: 400 }
      );
    }

    // Supabase controls signed upload expiry; this call does not set a TTL.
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
