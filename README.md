# Clinical RAG Platform

A production-quality Clinical Retrieval-Augmented Generation (RAG) platform designed for evidence-grounded question answering over synthetic clinical documents, featuring precise citations, clinical guardrails, and automated evaluation.

## Project Goal
Enable clinicians and researchers to query synthetic medical records and clinical practice guidelines, receiving verified, evidence-backed answers with exact source citations while maintaining safety and mitigating hallucinations through medical guardrails.

## Planned Architecture
- **Ingestion & Parsing**: Document extraction pipeline processing clinical documents and guidelines into structured text and tables.
- **Hybrid Retrieval**: Dense vector retrieval (Qdrant) combined with sparse keyword retrieval (BM25) and reciprocal rank fusion / reranking.
- **Generation & Citations**: Evidence-grounded response generation with sentence-level clinical source attribution.
- **Guardrails**: Input and output safety checks, scope boundaries, and clinical consistency verification.
- **Observability & Evaluation**: Continuous evaluation metrics (faithfulness, answer relevance, citation recall) and telemetry traces.

## Status (Stage 1 - Project Foundation)
Currently implemented and verified:
- [x] Folder structure for production RAG modules and data separation.
- [x] Configuration management via `pydantic-settings` (`app/core/config.py`).
- [x] FastAPI application initialization (`app/main.py`) with root service info endpoint (`GET /`).
- [x] Health check endpoint (`GET /api/v1/health`) via `APIRouter` (`app/api/health.py`).
- [x] Automated test suite using `pytest` and `httpx` (`tests/test_health.py`).
- [x] Code style enforcement and linting configured with `ruff` (`pyproject.toml`).
- [x] GitHub Actions CI workflow written (`.github/workflows/ci.yml`) for push and pull requests on `main` (not yet run on GitHub).

## How to Run Locally

### 1. Prerequisites
- Python 3.11+
- Virtual environment (`.venv`)

### 2. Setup & Installation
```bash
# Clone the repository and navigate to root
cd clinical-rag-platform

# Create and activate virtual environment
python3.11 -m venv .venv
source .venv/bin/activate

# Install development dependencies
pip install -r requirements-dev.txt

# Configure environment variables
cp .env.example .env
```

### 3. Start the API Server
```bash
uvicorn app.main:app --reload --port 8000
```
- Root endpoint: http://localhost:8000/
- Health check: http://localhost:8000/api/v1/health
- Interactive API Docs (Swagger): http://localhost:8000/docs

## How to Run Tests and Linting
```bash
# Run test suite
pytest -v

# Run linter
ruff check .
```

## Coming Soon
### How to Run with Docker
- Multi-container orchestration with Docker Compose (`api`, `postgres:16`, `qdrant`).
- Automated container health checks and persistent storage volumes.
