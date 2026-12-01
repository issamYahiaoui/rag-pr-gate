# Build context: repository root (the image bundles the corpus and the eval set).
FROM python:3.12-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app/backend

COPY backend/pyproject.toml backend/uv.lock backend/.python-version backend/README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY backend/src ./src
RUN uv sync --frozen --no-dev
COPY corpus /app/corpus
COPY evals /app/evals

ENV PATH="/app/backend/.venv/bin:$PATH" \
    GATE_CORPUS_DIR=/app/corpus \
    GATE_EVAL_FILE=/app/evals/cases.jsonl \
    PYDANTIC_AI_NO_BANNER=1 \
    PORT=8000
RUN useradd --create-home --uid 10001 gate
USER gate
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["python", "-c", "from rag_pr_gate.api.app import main; main()"]
