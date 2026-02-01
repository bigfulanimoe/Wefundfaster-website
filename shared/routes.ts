import { z } from 'zod';
import { insertLeadSchema, leads } from './schema';

export const api = {
  leads: {
    create: {
      method: 'POST' as const,
      path: '/api/leads',
      input: insertLeadSchema,
      responses: {
        201: z.custom<typeof leads.$inferSelect>(),
        400: z.object({ message: z.string() }),
      },
    },
  },
};
