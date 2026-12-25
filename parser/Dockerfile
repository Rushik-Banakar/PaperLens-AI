FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
WORKDIR /app

RUN pip install --no-cache-dir uv==0.7.6

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-cache

# Download the layout and table models now: the running container has no internet.
RUN HF_HOME=/tmp/hf python -c "from pathlib import Path; \
from docling.utils.model_downloader import download_models; \
download_models(Path('/opt/models'), with_form_field_classifier=False, \
with_code_formula=False, with_picture_classifier=False, with_rapidocr=False)" \
    && rm -rf /tmp/hf

ENV DOCLING_ARTIFACTS_PATH=/opt/models HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    OMP_NUM_THREADS=4 HOME=/tmp

COPY parser ./parser
COPY tests ./tests

RUN useradd --system --uid 10001 appuser \
    && mkdir /run/parser && chown appuser /run/parser
USER appuser

CMD ["python", "-m", "parser.server"]
