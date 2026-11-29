ARG PYTHON_BASE_IMAGE
FROM ${PYTHON_BASE_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY runtime/api/requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir --requirement /tmp/requirements.txt

COPY --chown=65532:65532 runtime/api /app/runtime/api
COPY --chown=65532:65532 runtime/__init__.py runtime/security.py runtime/audit.py runtime/rate_limit.py runtime/observability.py /app/runtime/
COPY --chown=65532:65532 database/schemas /app/database/schemas
COPY --chown=65532:65532 config/group.yaml /app/config/group.yaml
COPY --chown=65532:65532 agents/company-a.yaml /app/agents/company-a.yaml

USER 65532:65532
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2)" || exit 1

CMD ["uvicorn", "runtime.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
