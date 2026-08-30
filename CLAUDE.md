# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

`open-extract-api` is a locally runnable agentic document extraction MVP (see `README.md` for the full picture): a FastAPI backend under `src/` plus a Streamlit frontend under `frontend/`. A PDF is processed one page at a time and streamed back to the frontend as NDJSON (`POST /v1/parse/stream`), producing per-page annotated images, Markdown (tables as HTML), plain text, and canonical JSON blocks with pixel-space bounding boxes.

All spec phases (A–J) are wired in: Docling native extraction (native-text-layer only; its own built-in OCR is disabled via `do_ocr=False` so it doesn't shadow the pipeline's own fallback), a RapidOCR fallback (`src/infrastructure/unlimited_ocr/`), a conservative Docling/OCR merge (`src/application/merge.py`), a small LangGraph state machine routing per page (`src/agents/`), and an optional Gemini VLM last-resort fallback (`src/infrastructure/gemini/`, auto-disabled without `GEMINI_API_KEY`). Check `git log` before assuming this list is still accurate.

## Commands

Both `src/` (backend, repo root) and `frontend/` are separate `uv`-managed projects with their own `pyproject.toml`/`uv.lock`.

Backend (run from repo root):
- Install: `uv sync`
- Run dev server: `uv run uvicorn src.main:app --reload`
- Lint: `uv run ruff check .` / autofix: `uv run ruff check --fix .`
- Format: `uv run ruff format .`
- Tests: `uv run pytest -q` (unit tests are fast; `tests/integration/` runs real Docling/RapidOCR extraction — no Gemini API key needed, it's mocked via stub `VisionPageExtractor`s in tests)

Frontend (run from `frontend/`):
- Install: `uv sync`
- Run: `uv run streamlit run app.py`
- Lint/format: same `ruff` commands, using `frontend/ruff.toml`

## Code style (enforced by `ruff.toml`)

- Line length 150, double quotes, Google-style docstrings, target Python 3.12.
- A broad rule set is enabled (pyflakes, isort, pyupgrade, bugbear, pep8-naming, docstrings, annotations, simplify, tryceratops, pathlib, etc.) — run `uv run ruff check .` before considering work done.
- `B008` (function calls in argument defaults) is intentionally allowed — needed for FastAPI's `Depends(...)` pattern.
- Imports: `src` is configured as first-party for import sorting.

## Architecture rules worth preserving

- Routes in `src/api/` stay thin (HTTP only); orchestration lives in `src/application/`; provider SDK types never leave `src/infrastructure/*`.
- Every extraction provider maps into the canonical models in `src/domain/models.py` before touching the renderer, annotator, or frontend — no raw provider payloads escape their adapter.
- Bounding boxes are always canonicalized to rendered-page-PNG pixel space, top-left origin (see `BoundingBox.from_pixels`/`from_normalized`); Docling's bottom-left PDF-point boxes are converted in `src/infrastructure/docling/mapper.py`, Gemini's normalized boxes in `src/infrastructure/gemini/mapper.py`.
- Tables are always rendered as HTML `<table>` (never Markdown pipe tables) via `src/rendering/html_table.py`; blank cells stay blank, values are never invented.
- The frontend (`frontend/`) only ever talks to the backend over HTTP — never import backend code from Streamlit.
- The LangGraph in `src/agents/` stays a thin router: node functions call into `src/infrastructure/*` extractors and `src/application/merge.py`; they don't contain extraction or merge logic themselves. A node failure (OCR/Gemini) degrades to an empty result rather than raising, so one page's fallback attempt never aborts the run — see `src/agents/nodes/ocr.py` and `gemini.py`.
