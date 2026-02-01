import type { Express } from "express";
import type { Server } from "http";
import { storage } from "./storage";
import { api } from "@shared/routes";
import { z } from "zod";
import { sendLeadEmail } from "./outlook";

const leadSubmissionSchema = z.object({
  propertyType: z.string(),
  fundingType: z.string(),
  timeline: z.string(),
  city: z.string(),
  state: z.string(),
  price: z.string(),
  name: z.string(),
  email: z.string().email(),
  phone: z.string(),
});

export async function registerRoutes(
  httpServer: Server,
  app: Express
): Promise<Server> {
  app.post(api.leads.create.path, async (req, res) => {
    try {
      const input = api.leads.create.input.parse(req.body);
      const lead = await storage.createLead(input);
      res.status(201).json(lead);
    } catch (err) {
      if (err instanceof z.ZodError) {
        res.status(400).json({ message: err.errors[0].message });
        return;
      }
      throw err;
    }
  });

  app.post("/api/submit-deal", async (req, res) => {
    try {
      const lead = leadSubmissionSchema.parse(req.body);
      
      await sendLeadEmail(lead);
      
      res.status(200).json({ success: true, message: "Application submitted successfully" });
    } catch (err) {
      console.error("Error submitting deal:", err);
      if (err instanceof z.ZodError) {
        res.status(400).json({ success: false, message: err.errors[0].message });
        return;
      }
      res.status(500).json({ success: false, message: "Failed to submit application. Please try again." });
    }
  });

  return httpServer;
}
