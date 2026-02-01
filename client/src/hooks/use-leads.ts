import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, type InsertLead } from "@shared/routes";

export function useCreateLead() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: async (data: InsertLead) => {
      // Validate data with Zod before sending if needed, 
      // though apiRequest handles the fetch call
      const res = await fetch(api.leads.create.path, {
        method: api.leads.create.method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });

      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.message || 'Failed to submit lead');
      }

      return api.leads.create.responses[201].parse(await res.json());
    },
    // We don't necessarily need to invalidate a list here as this is a public submission form,
    // but good practice if we had an admin dashboard
    onSuccess: () => {
      // Optional: queryClient.invalidateQueries({ queryKey: [api.leads.list.path] })
    },
  });
}
