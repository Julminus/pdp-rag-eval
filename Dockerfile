# One image for the API and the UI. The virtualenv is built with uv (git is needed only
# here, for the llm-evalkit dependency) and copied into a slim runtime image.
FROM python:3.12-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --locked --no-dev --extra ui --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --extra ui --no-editable

FROM python:3.12-slim
RUN useradd --create-home --uid 1000 pdp && install -d -o pdp -g pdp /app/data/cache
COPY --from=build /app/.venv /app/.venv
# the law's text, and the UI's page (streamlit runs a file)
COPY data/uu-27-2022.txt /app/data/
COPY src/pdp_rag_eval/ui.py /app/ui.py
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PDP_CACHE=/app/data/cache
WORKDIR /app
USER pdp
EXPOSE 8000 8501
CMD ["pdp-rag", "serve", "--host", "0.0.0.0"]
