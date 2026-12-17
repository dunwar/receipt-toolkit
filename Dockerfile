FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir ".[mcp]" \
    && useradd --create-home --uid 10001 appuser

USER appuser

ENTRYPOINT ["receipt-toolkit-mcp"]
