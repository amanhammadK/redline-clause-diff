import { analyzeSentiment } from "../src/analyzer.js";

describe("Analyzer Logic", () => {
    it("should analyze negative sentiment", () => {
        const result = analyzeSentiment({
            text: "This is a clear breach of contract and a penalty will apply."
        });
        
        expect(result.sentiment).toBe("negative");
        expect(result.confidence).toBeGreaterThan(0.8);
    });

    it("should analyze positive sentiment", () => {
        const result = analyzeSentiment({
            text: "Both parties agree to a favorable settlement."
        });
        
        expect(result.sentiment).toBe("positive");
    });
});
