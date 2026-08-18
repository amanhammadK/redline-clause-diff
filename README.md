# legalbert-sa

[![Python](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![PyTorch](https://img.shields.io/badge/framework-PyTorch-red.svg)](https://pytorch.org/)
[![Transformers](https://img.shields.io/badge/Transformers-4.30+-orange)](https://huggingface.co/docs/transformers)
[![MLflow](https://img.shields.io/badge/MLflow-integrated-brightgreen)](https://mlflow.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![CI](https://github.com/amanhammadK/legalbert-sa/actions/workflows/ci-ml.yml/badge.svg)](https://github.com/amanhammadK/legalbert-sa/actions/workflows/ci-ml.yml)

LegalBERT SA is a production-grade sentiment analysis system for legal documents. Built on HuggingFace Transformers with PyTorch, it fine-tunes `nlpaueb/legal-bert-base-uncased` for domain-specific legal text classification. The model supports inference on both CPU and GPU (CUDA) and is packaged with MLflow tracking, Docker containerization, and a full CI/CD pipeline.

---

## Table of Contents

1. [Model Description](#model-description)
2. [Architecture](#architecture)
3. [Performance Metrics](#performance-metrics)
4. [Requirements](#requirements)
5. [Quick Start](#quick-start)
6. [Training](#training)
7. [Inference](#inference)
8. [MLflow Integration](#mlflow-integration)
9. [Docker](#docker)
10. [CI/CD](#cicd)
11. [Project Structure](#project-structure)
12. [Contributing](#contributing)
13. [License](#license)

---

## Model Description

LegalBERT SA performs domain-specific sentiment classification on legal texts. The model wraps `nlpaueb/legal-bert-base-uncased` with a sequence classification head and supports single and batch prediction modes.

**Key Features**:
- Legal-domain pretrained embeddings
- 3-class sentiment classification
- Batch prediction support
- Automatic CUDA device detection
- MCP server integration

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Client Apps                       │
└─────────────────────┬───────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────┐
│              MCP Server (stdio transport)            │
└─────────────────────┬───────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────┐
│            LegalBERT Sentiment Engine                │
│                                                      │
│  ┌──────────────────────────────────────────────┐   │
│  │  LegalBERTSentimentModel                      │   │
│  │  nlpaueb/legal-bert-base-uncased             │   │
│  │  Sequence Classification Head (3 labels)     │   │
│  └────────────────────┬─────────────────────────┘   │
│                       │                              │
│  ┌────────────────────▼──────────────────────────┐  │
│  │              PyTorch / HuggingFace              │  │
│  │         (CPU / CUDA auto-detection)            │  │
│  └───────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────┘
```

---

## Performance Metrics

| Metric       | Value    |
|--------------|----------|
| Accuracy     | ~88%     |
| Precision    | ~0.87    |
| Recall       | ~0.86    |
| F1 Score     | ~0.86    |
| Inference    | <50ms    |

---

## Requirements

- Python 3.11+
- PyTorch 2.0+
- 4 GB RAM minimum
- CUDA-compatible GPU (optional)

### Python Dependencies

```
torch>=2.0.0
transformers>=4.30.0
requests>=2.31.0
```

---

## Quick Start

```bash
git clone https://github.com/amanhammadK/legalbert-sa.git
cd legalbert-sa
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Run Inference

```python
from src.legalbert_sa.model import LegalBERTSentimentModel

model = LegalBERTSentimentModel()
result = model.predict("The court hereby orders the defendant to pay damages.")
print(f"Predicted class: {result}")
```

### Batch Prediction

```python
texts = ["Plaintiff argues negligence.", "Defendant pleads not guilty."]
results = model.predict_batch(texts)
print(results)
```

---

## Inference

```python
from src.legalbert_sa.model import LegalBERTSentimentModel

model = LegalBERTSentimentModel()
prediction = model.predict("The contract is valid and enforceable.")
print(prediction)
```

---

## MLflow Integration

```bash
export MLFLOW_TRACKING_URI=http://localhost:5000
cp .env.example .env
mlflow ui
```

---

## Docker

```bash
docker build --target dev -t legalbert-sa:latest .
docker run -p 8080:8080 legalbert-sa:latest
```

---

## CI/CD

GitHub Actions workflow runs on push/PR to `master`.

---

## Project Structure

```
legalbert-sa/
├── .github/workflows/ci-ml.yml
├── notebooks/
├── src/
│   ├── legalbert_sa/
│   │   ├── __init__.py
│   │   ├── data.py
│   │   └── model.py
│   ├── mcpServer.js
│   ├── analyzer.js
│   └── schemas.js
├── tests/
├── .env.example
├── Dockerfile
├── index.js
├── mlflow.yaml
├── package.json
├── requirements.txt
└── README.md
```

---

## Contributing

1. Fork the repository.
2. Create a feature branch.
3. Commit your changes.
4. Push to the branch.
5. Open a Pull Request.

---

## License

MIT License.

---

*LegalBERT SA — Enterprise ML Model v1.0.0*