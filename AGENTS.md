# Repository Guidelines

## Project Structure & Module Organization

Application code lives under `src/`; the current entry point is `src/main.py`. Keep new API routes, schemas, services, and configuration in focused modules beneath `src/` rather than expanding the entry point. Add tests under `tests/`, mirroring the source layout—for example, tests for `src/routes/documents.py` should live in `tests/routes/test_documents.py`. Project metadata and dependencies are defined in `pyproject.toml`, exact dependency versions are captured in `uv.lock`, and lint/format rules live in `ruff.toml`.

## Build, Test, and Development Commands

This project uses Python 3.12+ and `uv` for environment and dependency management.

- `uv sync --dev`: create or update the virtual environment from `uv.lock`, including development tools.
- `uv run python src/main.py`: run the current command-line entry point.
- `uv run uvicorn src.main:app --reload`: run the FastAPI development server once an `app` object is exposed from `src/main.py`.
- `uv run ruff check .`: run linting and import checks.
- `uv run ruff check . --fix`: apply safe automatic lint fixes.
- `uv run ruff format .`: format Python sources.
- `uv run pytest`: run tests after `pytest` and a test suite are added.

## Coding Style & Naming Conventions

Use four-space indentation, double-quoted strings, and a maximum line length of 150 characters. Ruff targets Python 3.12, sorts imports, enforces modern syntax and type annotations, limits McCabe complexity to 10, and expects Google-style docstrings. Use `snake_case` for modules, functions, and variables; `PascalCase` for classes and Pydantic models; and `UPPER_SNAKE_CASE` for constants. Type public function parameters and return values.

## Testing Guidelines

No tests or coverage threshold are currently configured. New behavior should include focused pytest tests named `test_*.py`, with test functions named `test_<behavior>`. Cover successful requests, validation failures, and service error paths. Avoid external network calls in unit tests; replace them with fixtures or mocks.

## Commit & Pull Request Guidelines

History currently contains only `initial commit`, so no established commit convention exists. Use short, imperative subjects such as `Add document extraction endpoint`, and keep each commit scoped to one logical change. Pull requests should explain the purpose and implementation, list verification commands, link relevant issues, and document API or configuration changes. Include sample requests and responses when endpoint behavior changes.

## Security & Configuration

Load local secrets through environment variables (supported by `python-dotenv`). Never commit `.env` files, credentials, uploaded documents, or extracted sensitive content. Add sanitized examples to `.env.example` when introducing required settings.
