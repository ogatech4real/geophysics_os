import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";

export async function GET() {
  try {
    const supabase = await supabaseServer();
    
    // Check database connectivity
    const { error: dbError } = await supabase.from("projects").select("id").limit(1);
    
    // Check auth
    const { data: authData, error: authError } = await supabase.auth.getUser();
    
    const status = {
      status: "healthy",
      timestamp: new Date().toISOString(),
      services: {
        database: dbError ? "unhealthy" : "healthy",
        auth: authError ? "unhealthy" : "healthy",
      },
    };
    
    const isHealthy = !dbError && !authError;
    
    return NextResponse.json(status, { status: isHealthy ? 200 : 503 });
  } catch (error) {
    return NextResponse.json(
      {
        status: "unhealthy",
        timestamp: new Date().toISOString(),
        error: error instanceof Error ? error.message : "Unknown error",
      },
      { status: 503 }
    );
  }
}
