# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run a single test
pytest tests/test_translate.py::test_translate_single -v

# Start the service locally
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Convert HuggingFace model to CTranslate2 format (run once before first start)
python convert_model.py

# Docker
docker-compose up --build
```

There is no `Makefile` or linting config in this repo. Project metadata and dependencies are in `pyproject.toml`.

## Architecture

**Translation Service** is a FastAPI application that wraps the NLLB-200 model (Meta) via CTranslate2 for CPU-optimized inference (int8 quantization). It exposes a REST API for translating text between 200+ languages.

### Core data flow

1. Request arrives at `app/routes/translate.py` → validated via Pydantic models (`app/models.py`)
2. Route receives `TranslationEngine` via FastAPI Dependency Injection (`app/dependencies.py`)
3. Engine resolves language codes (`app/languages.py`: ISO 639-1 → FLORES-200 format), tokenizes, runs beam search via CTranslate2, detokenizes
4. Response returned

### Key components

- **`app/translator.py`** — `TranslationEngine`. Instantiated in lifespan (`app/main.py`), stored in `app.state`. Holds the CTranslate2 translator and tokenizer in memory.
- **`app/config.py`** — Pydantic `Settings` (reads from `.env`). Controls model path, compute type, thread counts, beam size, input limits, CORS origins.
- **`app/languages.py`** — `LANG_CODE_MAP` and `resolve_lang_code()` for ISO 639-1 ↔ FLORES-200 mapping.
- **`app/dependencies.py`** — FastAPI dependencies: `get_engine()` returns engine from `app.state` and checks readiness.
- **`app/exceptions.py`** — Custom exceptions (`ModelNotReadyError`, `UnsupportedLanguageError`, `TextTooLongError`) with global handlers.
- **`app/metrics.py`** — Prometheus metrics (request count, latency, active translations). Endpoint: `/metrics`.
- **`app/routes/translate.py`** — Three endpoints: `POST /api/v1/translate`, `POST /api/v1/translate/batch` (up to 32 texts), `GET /api/v1/languages`.

### Language codes

Users submit ISO 639-1 codes (e.g. `en`, `ru`). Internally they are mapped to FLORES-200 codes (`eng_Latn`, `rus_Cyrl`) before tokenization. Both formats are accepted. The mapping lives in `app/languages.py`.

### Model variants (configured via `TRANSLATE_MODEL_NAME` + `TRANSLATE_CT2_MODEL_PATH`)

| Model | Size | Quality |
|---|---|---|
| `facebook/nllb-200-distilled-600M` | ~600 MB | default |
| `facebook/nllb-200-distilled-1.3B` | ~1.3 GB | better |
| `facebook/nllb-200-3.3B` | ~3.3 GB | best |

### Tests

Tests in `tests/test_translate.py` use FastAPI dependency overrides to mock `TranslationEngine` — no real model is needed. `pytest-asyncio` is used for async endpoint testing.
