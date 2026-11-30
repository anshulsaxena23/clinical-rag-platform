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

## Status (Stage 1 - Project Foundation & Hardening)
Currently implemented and verified:
- [x] Folder structure for production RAG modules and data separation.
- [x] Configuration management via `pydantic-settings` (`app/core/config.py`).
- [x] FastAPI application initialization (`app/main.py`) with root service info endpoint (`GET /`).
- [x] Liveness endpoint (`GET /api/v1/health`) verifying API process availability.
- [x] Readiness endpoint (`GET /api/v1/ready`) actively verifying PostgreSQL and Qdrant connectivity.
- [x] Multi-container orchestration via Docker Compose (`api`, `postgres:16`, `qdrant`).
- [x] Container health checks with startup dependency chaining (API waits for PostgreSQL and Qdrant to be healthy).
- [x] Persistent named Docker volumes for PostgreSQL and Qdrant storage.
- [x] Reproducible dependency locking with `requirements.lock` and `requirements-dev.lock`.
- [x] Automated test suite using `pytest` and `httpx` (`tests/test_health.py`).
- [x] Code style enforcement and linting configured with `ruff` (`pyproject.toml`).
- [x] GitHub Actions CI workflow configured (`.github/workflows/ci.yml`) using locked dependencies.

## How to Run Locally

### 1. Prerequisites
- Python 3.11+
- Virtual environment (`.venv`)
- Docker & Docker Compose (optional for local standalone, required for full stack)

### 2. Setup & Installation (Virtual Environment)
```bash
# Clone the repository and navigate to root
cd clinical-rag-platform

# Create and activate virtual environment
python3.11 -m venv .venv
source .venv/bin/activate

# Install locked development dependencies
pip install -r requirements-dev.lock

# Configure environment variables
cp .env.example .env
```

### 3. Start the API Server Directly
```bash
uvicorn app.main:app --reload --port 8000
```
- Root endpoint: http://localhost:8000/
- Liveness check: http://localhost:8000/api/v1/health
- Readiness check: http://localhost:8000/api/v1/ready
- Interactive API Docs (Swagger): http://localhost:8000/docs

---

## How to Run with Docker

To orchestrate the full stack including PostgreSQL, Qdrant vector database, and the FastAPI application:

```bash
# Build and start all services in detached mode
docker compose up --build -d

# Check service health and status
docker compose ps
```

### Endpoints Behavior
- **Liveness probe** (`GET /api/v1/health`): Checks only that the API service is up and serving requests.
- **Readiness probe** (`GET /api/v1/ready`): Actively queries both PostgreSQL (`SELECT 1;`) and Qdrant (`/healthz` and collections) to ensure all backing datastores are ready to handle queries.

> [!WARNING]
> **Data Persistence Warning:** Never use `docker compose down -v` unless you intentionally want to wipe all local data. The `-v` flag permanently removes persistent Docker volumes (`postgres_data` and `qdrant_data`), erasing stored medical records and vector indexes. To stop containers safely while preserving data, run:
> ```bash
> docker compose down
> ```

---

## How to Regenerate Dependency Lock Files

To maintain deterministic builds across environments, production and test dependencies are pinned in `requirements.lock` and `requirements-dev.lock`.

If you update version constraints in `requirements.txt` or `requirements-dev.txt`, regenerate the lock files using Python 3.11:

```bash
# 1. In a clean Python 3.11 environment, install runtime dependencies:
pip install -r requirements.txt

# 2. Export exact pinned runtime packages to requirements.lock:
pip freeze > requirements.lock

# 3. Install development dependencies:
pip install -r requirements-dev.txt

# 4. Generate requirements-dev.lock (referencing requirements.lock and freezing dev-only packages):
echo "# Exact development and test dependencies locked for Python 3.11" > requirements-dev.lock
echo "-r requirements.lock" >> requirements-dev.lock
python -c '
with open("requirements.lock") as f:
    prod = {line.split("==")[0].lower() for line in f if "==" in line}
import subprocess
out = subprocess.check_output(["pip", "freeze"]).decode().strip().split("\n")
dev = [l for l in out if l.split("==")[0].lower() not in prod]
print("\n".join(sorted(dev)))
' >> requirements-dev.lock
```

---

## Synthetic Evaluation Dataset

This repository includes a deterministic, fully synthetic evaluation dataset to benchmark document parsing, table extraction, and evidence retrieval:
- **Synthetic Lab Reports (`data/synthetic_reports/`):** 12 PDF reports comprising 10 standard clinical panels (CBC, BMP, Lipid, CMP, Renal, Hepatic, multi-panel encounters, longitudinal follow-ups, and inpatient summaries) and 2 edge cases (a table split across page boundaries, and a rasterized scanned document with zero text layer).
- **Clinical Practice Guidelines (`data/clinical_guidelines/`):** 3 original generic guidelines covering adult hemoglobin thresholds, lipid targets, and electrolyte/renal homeostasis.
- **Ground-Truth JSON (`ground_truth/`):** Each document has a matching schema-validated JSON file detailing page counts, text layer flags, expected page phrases, and exact test result rows (with page numbers).
- **Clinical Safety Disclaimer:** All patient identities (e.g. `Test Patient 001`), identifiers (`SYN-0001`), and medical values are synthetic test fixtures and are **NOT FOR CLINICAL USE**.

### How to Generate and Verify Synthetic Data
```bash
# Generate all 15 synthetic PDFs and 15 ground-truth JSON definitions:
python scripts/generate_synthetic_data.py

# Sanity-check dataset structure, page counts, text layers, and split tables:
python scripts/verify_synthetic_data.py
```

---

## How to Run Tests and Linting
```bash
# Run test suite
pytest -v

# Run linter
ruff check .
```
