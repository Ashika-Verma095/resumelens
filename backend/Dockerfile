FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/huggingface \
    HF_HUB_CACHE=/opt/huggingface \
    ENABLE_DOCS=false \
    PORT=7860

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt

# Install the pinned CPU-only torch wheel first so the default CUDA wheel cannot be selected.
RUN python -m pip install --no-cache-dir torch==2.11.0+cpu \
    --index-url https://download.pytorch.org/whl/cpu
RUN python -m pip install --no-cache-dir -r requirements.txt

ARG INSTALL_OCR=false
COPY backend/requirements-ocr.txt ./requirements-ocr.txt
RUN if [ "$INSTALL_OCR" = "true" ]; then \
      python -m pip install --no-cache-dir -r requirements-ocr.txt; \
    fi

COPY backend/app ./app

# Bake both NLP models into the image; switch Hub offline mode on only afterward.
RUN python -m spacy download en_core_web_sm \
    && python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', cache_folder='/opt/huggingface')"

RUN useradd --create-home --uid 10001 resumelens \
    && chown -R resumelens:resumelens /app /opt/huggingface

ENV HF_HUB_OFFLINE=1
USER resumelens

EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:' + __import__('os').environ.get('PORT', '7860') + '/api/health', timeout=3)" || exit 1

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
