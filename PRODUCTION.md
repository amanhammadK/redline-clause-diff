# legalbert-sa

Legal text sentiment analysis using LegalBERT model

## Quick Start

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your credentials
python sentiment.py
```


## Tools

- **analyze_sentiment** — Analyze sentiment of legal text
- **batch_analyze** — Analyze multiple legal documents

## Docker

```bash
docker build -t legalbert-sa .
docker run -p 8080:8080 --env-file .env legalbert-sa
```

## Health Check

```bash
curl http://localhost:8080/health
```

## API

Connect via MCP protocol:
- **SSE endpoint:** `http://localhost:8080/sse`
- **Message endpoint:** `http://localhost:8080/message`

## License

MIT
