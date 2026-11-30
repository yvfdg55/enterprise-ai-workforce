ARG PYTHON_BASE_IMAGE
FROM ${PYTHON_BASE_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY runtime/langgraph/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

RUN addgroup --system --gid 65532 eaw && adduser --system --uid 65532 --gid 65532 eaw
COPY --chown=65532:65532 runtime/langgraph/app ./app
COPY --chown=65532:65532 runtime/__init__.py runtime/security.py runtime/audit.py runtime/rate_limit.py runtime/observability.py /app/runtime/
COPY --chown=65532:65532 database/schemas /app/database/schemas
USER 65532:65532

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
