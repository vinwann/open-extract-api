# open-extract-api

A locally runnable, agentic document extraction application — a FastAPI backend plus a Streamlit frontend, built to run entirely on a developer machine.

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
├── domain/                    canonical models, streaming events, quality gate, validation, provider protocols
├── application/               page pipeline, run orchestration, Docling/OCR merge strategy
├── agents/                    the small per-page LangGraph state machine
│   ├── graph.py                builds/compiles the graph
│   ├── routing.py               conditional-edge routing functions
│   ├── state.py                 PageExtractionState TypedDict
│   └── nodes/                   one function per graph node
├── infrastructure/
│   ├── pdf/                    pypdfium2 page inspection + rendering
│   ├── docling/                 Docling provider + canonical mapper (native-text-layer only)
│   ├── unlimited_ocr/            RapidOCR provider + mapper (local, no request limits)
│   ├── gemini/                   Gemini VLM provider + structured-output schema + mapper
│   └── storage/                  local run/page artifact paths
├── rendering/                  centralized Markdown + HTML table renderer
└── visualization/              bounding-box annotator (Pillow)
```

Every provider maps into one canonical page/block model before it reaches the renderer, the annotator, or the frontend — no provider-specific shapes leak out.

### Page pipeline

Provider extraction and fallback routing run inside a small LangGraph state machine, invoked once per page:

```text
START
 │
 ▼
native_extract (Docling, native text layer only)
 │
 ▼
assess_native ──accepted──────────────────────────────┐
 │ fallback                                            │
 ▼                                                      │
ocr (RapidOCR, only if enabled)                         │
 │                                                       │
 ▼                                                       │
assess_ocr ──accepted─────────────────────────────────►  │
 │ fallback                                              │
 ▼                                                        │
gemini (only if enabled + GEMINI_API_KEY set)             │
 │                                                        │
 ▼                                                        ▼
merge (conservative Docling/OCR merge, final quality/provenance rollup)
 │
 ▼
validate (deterministic structural checks)
 │
 ▼
END
```

Around that graph, `PagePipeline` renders the page to PNG, runs the graph, then renders Markdown, draws the annotated preview, and persists artifacts:

```text
PDF → render page to PNG → [page-extraction graph] → canonical blocks
    → central Markdown/HTML rendering → bounding-box annotation
    → persist artifacts → stream page result
```

Every page reports which stage(s) actually ran (`processing.native_used` / `ocr_used` / `vlm_used`) and, when a fallback occurred, *why* (`quality.reasons`, e.g. `"native text coverage too low"`).

A page-level failure that reaches the OCR or Gemini node never aborts the whole page: it degrades to an empty result for that stage and routing continues (falls through to the next stage, or to whatever was already produced). Only a hard failure in Docling itself fails the page.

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

## Configuring Gemini (optional)

Gemini is the last-resort fallback, only reached when both Docling and OCR fail the quality gate. To enable it:

1. Get an API key from [Google AI Studio](https://aistudio.google.com/).
2. Set `GEMINI_API_KEY=...` in `.env` (and optionally `GEMINI_MODEL`, default `gemini-2.5-flash`).

Gemini fallback automatically stays disabled — the graph never routes to it, and no client is constructed — while `GEMINI_API_KEY` is empty, regardless of `enable_gemini_fallback`. No API key is required to run the rest of the app.

## Configuring Unlimited OCR

The OCR fallback runs on [RapidOCR](https://github.com/RapidAI/RapidOCR), a permissively licensed (Apache-2.0), fully local OCR engine — no per-request API limits, hence "unlimited". Nothing to configure: it downloads its own small ONNX models on first use and then runs entirely offline. `UNLIMITED_OCR_MODEL` / `UNLIMITED_OCR_MAX_TOKENS` are reserved for future named-model configurability and are currently unused.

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

- The Docling/OCR merge is intentionally conservative: when native quality is poor but produced *some* block structure (e.g. a roughly-correct table region), that structure/geometry is kept and OCR's text becomes the page's plain-text output, but block-level text is not blended — there is no per-block OCR-to-bbox alignment in this MVP. When native produced no structure at all, OCR's blocks are used wholesale.
- Gemini is asked for normalized bounding boxes on a best-effort basis; a VLM's spatial grounding is not pixel-exact like Docling's, so Gemini-resolved pages may have fewer or looser bounding boxes than native/OCR-resolved ones.
- Docling's layout/table-structure models can occasionally misclassify small or sparse tables (e.g. as a picture) or collapse an entirely-empty column — this is a model-accuracy limitation, not a bug in the canonical mapping, and is exactly the kind of page the quality-gated fallback exists to catch.
- RapidOCR maps each detected text line to its own paragraph block (no paragraph/column grouping) — a deliberate MVP simplification.
- Pages are processed strictly sequentially, in-process — no horizontal scalability, no persistent job recovery, no multi-tenancy, no auth.
- List items are mapped one-per-block rather than grouped into a single ordered/unordered list block.
