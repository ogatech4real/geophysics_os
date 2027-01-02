import type { supabaseServer } from "@/lib/supabase/server";

type ServerClient = Awaited<ReturnType<typeof supabaseServer>>;
export const PROCESSING_UNAVAILABLE = "Processing is not enabled. Dataset registration is available, but no QC run will be queued.";

// Read actual database state, never a build-time client flag. Missing rows,
// missing migration, connectivity or permission errors all fail closed.
export async function workflowExecutionEnabled(supabase: ServerClient): Promise<boolean> {
  try {
    const { data, error } = await supabase.from("workflow_execution_gate")
      .select("enabled").eq("singleton", true).single();
    return !error && data?.enabled === true;
  } catch {
    return false;
  }
}
