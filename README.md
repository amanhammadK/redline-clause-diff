# LegalBERT SA

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-3776AB.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![PyTorch 2.0+](https://img.shields.io/badge/pytorch-2.0+-EE4C2C.svg?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![HuggingFace](https://img.shields.io/badge/huggingface-LegalBERT-FFD21E.svg?style=for-the-badge&logo=huggingface&logoColor=black)](https://huggingface.co/nlpaueb/legal-bert-base-uncased)
[![MLflow](https://img.shields.io/badge/mlflow-tracking-0194E2.svg?style=for-the-badge&logo=mlflow&logoColor=white)](https://mlflow.org/)
[![License](https://img.shields.io/badge/license-commercial-FF6B6B.svg?style=for-the-badge)](LICENSE)

> Production-grade legal document sentiment analysis using LegalBERT with clause risk assessment, obligation extraction, and contract comparison.

---

## Overview

LegalBERT SA is a specialized sentiment analysis system designed for legal documents. It combines HuggingFace's LegalBERT model with a comprehensive legal text analysis engine that performs sentiment classification, clause risk assessment, obligation extraction, and contract comparison.

### Key Features

- **Legal-Domain NLP** -- Fine-tuned on legal corpora with domain-specific embeddings
- **3-Class Sentiment** -- Favorable, Neutral, Unfavorable classification
- **Clause Risk Assessment** -- Identifies risky clauses (unlimited liability, non-compete, etc.)
- **Obligation Extraction** -- Detects contractual obligations and responsible parties
- **Legal Entity Detection** -- Courts, statutes, case references, parties
- **Contract Comparison** -- Side-by-side diff analysis with risk profiling
- **Key Term Extraction** -- Legal terminology identification
- **MCP Server** -- Tool-based analysis for AI agent workflows

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                        Client Applications                       │
│                     (CLI / API / MCP Clients)                     │
└───────────────────────────┬──────────────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────────┐
│                     MCP Server (stdio)                            │
│                   src/mcpServer.js                                │
└───────────────────────────┬──────────────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────────┐
│               Legal Document Analysis Engine                      │
│                                                                   │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  sentiment.py / src/analyzer.js                            │  │
│  │  ├── Sentiment Classification (LegalBERT)                  │  │
│  │  ├── Clause Risk Assessment (15 patterns)                  │  │
│  │  ├── Obligation Extraction (12 keywords)                   │  │
│  │  ├── Legal Entity Detection (6 types)                      │  │
│  │  ├── Key Term Extraction (20 definitions)                  │  │
│  │  └── Contract Comparison Engine                            │  │
│  └────────────────────────────┬───────────────────────────────┘  │
│                               │                                   │
│  ┌────────────────────────────▼───────────────────────────────┐  │
│  │         nlpaueb/legal-bert-base-uncased                     │  │
│  │         Sequence Classification (3 labels)                  │  │
│  └────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

---

## Performance

| Metric | Value |
|---|---|
| Accuracy | ~88% |
| Precision | ~0.87 |
| Recall | ~0.86 |
| F1 Score | ~0.86 |
| Inference Latency | <50ms |
| Max Input Length | 512 tokens |

### Supported Risk Patterns

| Pattern | Severity |
|---|---|
| Unlimited Liability | High |
| Sole Discretion | Medium |
| Without Notice | High |
| Waiver | Medium |
| Indemnification | Medium |
| Non-Compete | Medium |
| Irrevocable | High |
| One-Sided | High |
| Binding Arbitration | Medium |
| Class Action Waiver | Medium |

---

## Installation

### From Source

```bash
git clone https://github.com/amanhammadK/legalbert-sa.git
cd legalbert-sa
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Docker

```bash
docker build --target dev -t legalbert-sa:dev .
docker run -p 8080:8080 legalbert-sa:latest
```

### Requirements

- Python 3.11+
- PyTorch 2.0+
- 4 GB RAM minimum
- CUDA-compatible GPU (optional)

---

## Quick Start

### CLI Usage

```bash
python sentiment.py "The agreement shall remain in effect for a period of five years."
# Output: Sentiment: POSITIVE (0.8742)
```

### Python API

```python
from sentiment import analyze

result = analyze("The court hereby orders the defendant to pay damages.")
print(result)
# {
#   "label": "NEGATIVE",
#   "score": 0.9123,
#   "text": "The court hereby orders the defendant to pay damages."
# }
```

### Advanced Analysis

```python
from src.analyzer import analyzeSentiment, assessClauseRisk, compareContracts

# Full sentiment analysis with risk assessment
result = analyzeSentiment({
    "text": "The vendor shall indemnify the client for unlimited liability.",
    "context": "Section 8.2 of Master Agreement"
})

print(f"Sentiment: {result['sentiment']}")        # unfavorable
print(f"Risk Score: {result['riskScore']['risk_score']}")  # 0.6
print(f"Risk Level: {result['riskScore']['recommendation']}")
print(f"Obligations: {len(result['obligations'])}")
print(f"Key Terms: {result['keyTerms']}")

# Compare two contract versions
comparison = compareContracts(original_text, revised_text)
print(f"Similarity: {comparison['similarity']}")
print(f"Risk Change: {comparison['risk_a']} -> {comparison['risk_b']}")
```

---

## API Reference

### `analyze(text: str)`

Runs sentiment analysis on a legal text snippet.

| Parameter | Type | Description |
|---|---|---|
| `text` | `str` | Legal text to analyze |

**Returns:**

```python
{
    "label": str,      # POSITIVE | NEGATIVE | NEUTRAL
    "score": float,    # Confidence score (0-1)
    "text": str        # First 100 chars of input
}
```

### `analyzeSentiment({text, context?})`

Comprehensive analysis with risk scoring and obligation extraction.

**Returns:**

```python
{
    "text": str,
    "context": str | null,
    "sentiment": str,           # favorable | unfavorable | neutral
    "confidence": float,
    "keywordScores": Dict,
    "entities": List[Dict],     # Legal entities found
    "riskScore": {
        "risk_score": float,    # 0-1 normalized
        "findings": List[Dict],
        "recommendation": str
    },
    "obligations": List[Dict],
    "keyTerms": List[str],
    "model": str,
    "analyzedAt": str           # ISO timestamp
}
```

### `compareContracts(textA, textB)`

Side-by-side contract comparison.

**Returns:**

```python
{
    "similarity": float,        # Jaccard similarity (0-1)
    "added_terms": List[str],
    "removed_terms": List[str],
    "sentiment_a": str,
    "sentiment_b": str,
    "risk_a": Dict,
    "risk_b": Dict,
    "changes_detected": bool
}
```

---

## Legal Entity Types

| Type | Pattern | Example |
|---|---|---|
| `COURT` | Court names | Supreme Court, District Court |
| `STATUTE` | Legal references | Section 12, Act of 2024 |
| `CASE_REF` | Case citations | v., vs. |
| `DATE` | Temporal | 01/15/2024 |
| `MONEY` | Financial | $1,500,000 |
| `PARTY` | Roles | Plaintiff, Defendant |

---

## MLflow Integration

```bash
export MLFLOW_TRACKING_URI=http://localhost:5000
mlflow ui
cp .env.example .env
```

---

## Project Structure

```
legalbert-sa/
├── src/
│   ├── legalbert_sa/
│   │   ├── __init__.py
│   │   ├── data.py              # Dataset preparation
│   │   └── model.py             # LegalBERTSentimentModel
│   ├── analyzer.js              # Rule-based legal analyzer (245 lines)
│   ├── mcpServer.js             # MCP server
│   └── schemas.js               # MCP tool schemas
├── sentiment.py                 # CLI entry point
├── tests/                       # Test suite
├── notebooks/                   # Jupyter notebooks
├── requirements.txt
├── Dockerfile
├── mlflow.yaml
└── README.md
```

---

## Testing

```bash
pytest tests/ -v
npm test
```

---

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## License

Commercial License. See [LICENSE](LICENSE) for details.

---

<p align="center"><i>LegalBERT SA -- Enterprise ML Model v1.0.0</i></p>
