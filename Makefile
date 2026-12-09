# Recipes stay single-line calls so they run the same under sh (Linux/CI) and cmd.exe.
# The CLI reads PDP_DATABASE_URL, else the compose.yaml pgvector (127.0.0.1:5434/pdp), and
# OLLAMA_URL, else http://127.0.0.1:11434 (bge-m3 must be pulled: `ollama pull bge-m3`).

.PHONY: help setup db lint format typecheck test test-ollama fetch ingest measure gate gate-record serve ui app clean

help:
	@echo "setup       install deps (+ pre-commit hooks)"
	@echo "db          start Postgres with pgvector (compose.yaml, 127.0.0.1:5434)"
	@echo "lint        ruff check + format check"
	@echo "format      apply ruff fixes and formatting"
	@echo "typecheck   mypy (strict) on src/"
	@echo "test        pytest with coverage (needs make db; uses a fake embedder)"
	@echo "test-ollama the tests that call bge-m3 through Ollama"
	@echo "fetch       re-download the law's text from Wikisource into data/"
	@echo "ingest      chunk, embed (bge-m3) and index all three strategies"
	@echo "measure     time the ingest into docs/results/ingest-s19.json"
	@echo "gate        the eval gate from its recordings (what CI runs; needs make db)"
	@echo "gate-record re-record the gate with the real models (Ollama), then commit gate/"
	@echo "serve       the API on 127.0.0.1:8000 (needs make db, make ingest and Ollama)"
	@echo "ui          the Streamlit page on :8501, over the API (uv sync --extra ui)"
	@echo "app         Postgres, the API and the UI in Docker (compose profile app)"

setup:
	uv sync
	uv run pre-commit install

db:
	docker compose up -d --wait postgres

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

typecheck:
	uv run mypy

test:
	uv run pytest --cov --cov-report=term-missing

test-ollama:
	uv run python -c "import os, subprocess, sys; os.environ['PDP_OLLAMA'] = '1'; sys.exit(subprocess.call(['pytest', '-m', 'ollama', '-v']))"

fetch:
	uv run pdp-rag fetch

ingest:
	uv run pdp-rag ingest

measure:
	uv run python scripts/measure_ingest.py --out docs/results/ingest-s19.json

gate:
	uv run pdp-rag gate

gate-record:
	uv run pdp-rag gate --record

serve:
	uv run pdp-rag serve

ui:
	uv run streamlit run src/pdp_rag_eval/ui.py

app:
	docker compose --profile app up -d --build --wait

clean:
	uv run python -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in (\".pytest_cache\", \".mypy_cache\", \".ruff_cache\", \"htmlcov\", \"dist\")]"
