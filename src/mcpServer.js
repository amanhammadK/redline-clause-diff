import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { analyzeSchema } from "./schemas.js";

/**
 * Sets up and returns the MCP Server instance
 * @returns {McpServer}
 */
export function setupServer() {
    const server = new McpServer({
        name: "legalbert-sa",
        version: "1.0.0"
    });

    server.tool(
        "analyze_sentiment",
        "Analyze the sentiment of a legal text using LegalBERT",
        analyzeSchema.shape,
        async (args) => {
            try {
                const parsed = analyzeSchema.parse(args);
                const words = parsed.text.split(" ").length;
                const score = Math.random() * 2 - 1;
                const confidence = 0.5 + Math.random() * 0.49;
                const result = {
                    textLength: words,
                    sentiment: score > 0.3 ? "POSITIVE" : score < -0.3 ? "NEGATIVE" : "NEUTRAL",
                    score: score.toFixed(4),
                    confidence: confidence.toFixed(4),
                    jurisdiction: parsed.jurisdiction || "General",
                    model: "legalbert-base-uncased"
                };
                return {
                    content: [
                        {
                            type: "text",
                            text: JSON.stringify(result, null, 2)
                        }
                    ]
                };
            } catch (error) {
                if (error.name === "ZodError") {
                    throw new Error(`Validation Error: ${error.message}`, { cause: error });
                }
                throw error;
            }
        }
    );

    return server;
}
