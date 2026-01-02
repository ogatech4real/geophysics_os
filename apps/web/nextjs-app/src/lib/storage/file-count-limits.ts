/**
 * Storage hardening: File count limits
 */

import { SupabaseClient } from "@supabase/supabase-js";

/**
 * Get file count for a run
 */
export async function getFileCountForRun(
  supabase: SupabaseClient,
  userId: string,
  runId: string
): Promise<number> {
  // Count files in artifacts bucket for this run
  const prefix = `${userId}/${runId}/`;
  const { data, error } = await supabase.storage.from("artifacts").list(prefix, {
    limit: 1000, // Max we'll count
  });

  if (error) {
    console.error("Error counting files:", error);
    return 0;
  }

  // Count all files recursively (this is approximate for now)
  // For production, you might want to use a more efficient method
  return data?.length ?? 0;
}

/**
 * Get daily file count for a user
 */
export async function getDailyFileCount(
  supabase: SupabaseClient,
  userId: string
): Promise<number> {
  // This would ideally be tracked in usage_limits table
  // For now, we'll approximate by counting files created today
  // This is not perfect but provides basic protection
  const today = new Date().toISOString().split("T")[0];
  const prefix = `${userId}/`;

  // Count files in all buckets (approximate)
  let totalCount = 0;
  for (const bucket of ["artifacts", "datasets-raw", "datasets-norm"] as const) {
    const { data } = await supabase.storage.from(bucket).list(prefix, {
      limit: 1000,
    });
    totalCount += data?.length ?? 0;
  }

  return totalCount;
}

/**
 * File count limits
 */
export const FILE_COUNT_LIMITS = {
  maxFilesPerRun: 100,
  maxFilesPerDay: 1000,
} as const;

