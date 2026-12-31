import { z } from "zod";

export type WorkflowPlugin = {
  name: string;
  version: string;
  description: string;
  configSchema: z.ZodType;
  expectedArtifacts: string[];
};
