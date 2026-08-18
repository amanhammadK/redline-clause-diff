#!/usr/bin/env python3
"""Legal Document Sentiment Analysis"""
from transformers import pipeline

def analyze(text: str):
    sa = pipeline("sentiment-analysis", model="nlpaueb/legal-bert-base-uncased")
    result = sa(text[:512])[0]
    return {"label": result["label"], "score": round(result["score"], 4), "text": text[:100]}

def main():
    import sys
    text = sys.argv[1] if len(sys.argv) > 1 else "The agreement shall remain in effect for a period of five years."
    result = analyze(text)
    print(f"Sentiment: {result['label']} ({result['score']:.4f})")

if __name__ == "__main__":
    main()
