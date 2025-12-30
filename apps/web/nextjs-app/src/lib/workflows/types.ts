import { z } from "zod";

export type WorkflowPlugin = {
  name: string;
  version: string;
  description: string;
  configSchema: z.ZodTypeAny;
  expectedArtifacts: string[];
};
