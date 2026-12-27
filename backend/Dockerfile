FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
WORKDIR /app

RUN pip install --no-cache-dir uv==0.7.6

# Install dependencies first, so Docker reuses this layer when only code changes. Compiling
# them now makes every start faster.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache --compile-bytecode

# The two small search models (about 150 MB). The app itself never downloads anything.
ENV SEARCH_MODELS_DIR=/opt/models
RUN python -c "from fastembed import TextEmbedding as E; \
from fastembed.rerank.cross_encoder import TextCrossEncoder as R; \
E('BAAI/bge-small-en-v1.5', cache_dir='/opt/models'); \
R('Xenova/ms-marco-MiniLM-L-6-v2', cache_dir='/opt/models')" \
    && chmod -R a+rX /opt/models
ENV HF_HUB_OFFLINE=1

COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app
RUN python -m compileall -q app

# Do not run the server as root.
RUN useradd --system --uid 10001 appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
