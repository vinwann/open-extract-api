# open-extract-api

A locally runnable, agentic document extraction application — a FastAPI backend plus a Streamlit frontend, in the spirit of LandingAI's Agentic Document Extraction, built to run entirely on a developer machine.

Upload a PDF, and it is processed **one page at a time**, streaming each finished page back to the browser immediately: an annotated preview image with bounding boxes, grounded Markdown (tables as HTML `<table>` blocks), plain text, and structured JSON blocks with page-pixel coordinates.

## Architecture

```text
Streamlit frontend  ──HTTP (multipart upload)──>  FastAPI backend
        <───────────── NDJSON stream ─────────────────┘
```

- **Backend** (`src/`): FastAPI app. No queue, no database, no background workers — pages are processed and streamed inside the request lifecycle.
- **Frontend** (`frontend/`): Streamlit app. Talks to the backend only over HTTP; it never imports backend code.
- **Storage**: local `.data/runs/{run_id}/` directories — no S3/Postgres/Redis.

Backend layout:

```text
src/
├── main.py                    FastAPI app instance
├── api/                       thin HTTP routes (health, parse/stream, artifacts)
├── core/                      settings, logging, exceptions, DI
├── domain/                    canonical models, streaming events, quality gate, provider protocols
├── application/               page pipeline + run orchestration (the actual logic)
├── infrastructure/
│   ├── pdf/                   pypdfium2 page inspection + rendering
│   ├── docling/                Docling provider + canonical mapper
│   └── storage/                local run/page artifact paths
├── rendering/                  centralized Markdown + HTML table renderer
└── visualization/              bounding-box annotator (Pillow)
```

Every provider maps into one canonical page/block model before it reaches the renderer, the annotator, or the frontend — no provider-specific shapes leak out.

### Page pipeline (current)

```text
PDF → render page to PNG → Docling extraction → canonical blocks
    → deterministic quality assessment → central Markdown/HTML rendering
    → bounding-box annotation → persist artifacts → stream page result
```

**Current MVP scope:** Docling is the only extraction provider wired in. The quality gate runs and is reported on every page (`quality.score` / `status` / `reasons`), but pages are not yet automatically routed to an OCR or Gemini fallback when quality is poor — that routing (Unlimited OCR, Docling/OCR merge, a small LangGraph state machine, and an optional Gemini VLM fallback) is the next phase and is not implemented yet. A pure-image or scanned page will currently show `status: "fallback"` with no fallback provider run.

## Requirements

- Python 3.12+
- [`uv`](https://docs.astral.sh/uv/) for dependency/environment management

## Local installation

```bash
git clone <this-repo>
cd open-extract-api
uv sync
cp .env.example .env   # optional: only needed to change defaults

cd frontend
uv sync
```

## Configuring Gemini (optional, not yet used)

The `.env` file has `GEMINI_API_KEY` / `GEMINI_MODEL` placeholders reserved for the upcoming Gemini VLM fallback phase. Gemini fallback automatically stays disabled while `GEMINI_API_KEY` is empty. There is nothing to configure yet in this MVP milestone.

## Configuring Unlimited OCR (optional, not yet used)

`UNLIMITED_OCR_MODEL` / `UNLIMITED_OCR_MAX_TOKENS` are reserved for the OCR fallback phase, which is not implemented yet in this milestone.

## Running it

Terminal 1 — backend:

```bash
uv run uvicorn src.main:app --reload
```

Terminal 2 — frontend:

```bash
cd frontend
uv run streamlit run app.py
```

Then open:

- Frontend: http://localhost:8501
- Backend: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs

Upload a PDF and click **Process Document**. Pages appear as soon as each one finishes; you can navigate between already-completed pages while later pages are still processing.

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness check |
| POST | `/v1/parse/stream` | Upload a PDF (`multipart/form-data`), stream NDJSON page results |
| GET | `/v1/runs/{run_id}` | Full assembled run result |
| GET | `/v1/runs/{run_id}/document.md` | Final concatenated document Markdown |
| GET | `/v1/runs/{run_id}/pages/{n}` | One page's JSON result |
| GET | `/v1/runs/{run_id}/pages/{n}/page.png` | Raw rendered page image |
| GET | `/v1/runs/{run_id}/pages/{n}/annotated.png` | Page image with bounding boxes drawn |

`POST /v1/parse/stream` form fields: `file` (required), `enable_ocr_fallback`, `enable_gemini_fallback`, `draw_bounding_boxes` (all boolean, default `true`), plus optional `first_page` / `last_page` / `quality_threshold`.

The response is `Content-Type: application/x-ndjson` — one JSON object per line: `run_started` → (`page_started`, `page_completed` | `page_failed`)\* → `run_completed`.

There is no authentication; these are local-development-only endpoints.

## Output format

Each `page_completed` event / page JSON contains: `width`/`height` (rendered PNG pixel dimensions), `markdown`, `text`, `blocks` (canonical `DocumentBlock`s), `quality`, `processing`, and image endpoint URLs. Tables are always rendered as HTML `<table>` elements (never Markdown pipe tables), preserving blank cells, row/column order, and `rowspan`/`colspan` — values are never invented.

## Bounding-box coordinate convention

All bounding boxes are in **rendered-page PNG pixel space**, top-left origin (`x` increases left→right, `y` increases top→bottom). Each block also carries `nx0/ny0/nx1/ny1`, the same box normalized to `[0.0, 1.0]` by page width/height. The annotator draws rectangles using these exact coordinates, so a block's JSON `bbox` always matches the rectangle shown on the annotated image.

## Generated `.data/` files

```text
.data/runs/{run_id}/
├── input.pdf
├── result.json
├── document.md
└── pages/{0001,0002,...}/
    ├── page.png
    ├── annotated.png
    ├── page.json
    └── page.md
```

`.data/` is git-ignored and only meant to last for the lifetime of local development.

## Development commands

Backend:

```bash
uv sync
uv run ruff format .
uv run ruff check .
uv run pytest -q
uv run uvicorn src.main:app --reload
```

Frontend:

```bash
cd frontend
uv sync
uv run ruff format .
uv run ruff check .
uv run streamlit run app.py
```

## Current MVP limitations

- No OCR fallback, no Docling/OCR merge, no LangGraph routing, and no Gemini VLM fallback yet — only Docling native extraction runs. The `enable_ocr_fallback` / `enable_gemini_fallback` request options are accepted but currently unused.
- Docling's layout/table-structure models can occasionally misclassify small or sparse tables (e.g. as a picture) or collapse an entirely-empty column — this is a model-accuracy limitation, not a bug in the canonical mapping, and is exactly the kind of page the (future) quality-gated fallback exists to catch.
- Pages are processed strictly sequentially, in-process — no horizontal scalability, no persistent job recovery, no multi-tenancy, no auth.
- List items are mapped one-per-block rather than grouped into a single ordered/unordered list block.
