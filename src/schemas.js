import { z } from "zod";

export const analyzeSchema = z.object({
    text: z.string().min(1).describe("The legal text to analyze for sentiment"),
    context: z.string().optional().describe("Optional context for the text"),
    jurisdiction: z.string().optional().describe("Jurisdiction to apply")
});
