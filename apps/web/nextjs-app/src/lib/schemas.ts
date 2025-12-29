import { z } from "zod";

export const ProjectCreateSchema = z.object({
  name: z.string().min(2).max(200),
  description: z.string().max(2000).optional().nullable(),
});

export type ProjectCreate = z.infer<typeof ProjectCreateSchema>;
