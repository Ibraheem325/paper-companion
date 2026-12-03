# Small official Python image (Linux, ARM on your M1)
FROM python:3.12-slim

# uv, copied from its official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app

# 1. Dependencies only (cached until pyproject.toml / uv.lock change)
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

# 2. Your code
COPY src ./src
RUN uv sync --frozen --no-dev

# 3. Download bge-small into the image, so the container starts without the internet
RUN uv run --no-sync python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5')"

# The LLM stays on your Mac (no M1 GPU inside Docker); host.docker.internal = your Mac
ENV LLM_URL=http://host.docker.internal:8080/v1/chat/completions
ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000
CMD ["fastapi", "run", "src/paper_companion/api/main.py", "--port", "8000"]