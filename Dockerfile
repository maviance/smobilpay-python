# Smobilpay S3P Python client — runnable container.
# Builds the package and runs the smoke-test harness.
FROM python:3.11-slim

WORKDIR /app

# Install the package + dev tooling in editable mode so `python -m smoke_test`
# can import both `smobilpay` and `smoke_test`.
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY smoke_test ./smoke_test
RUN pip install --no-cache-dir -e ".[dev]"

# Smoke-test entrypoint. Mount a smoke-test.json at /app/smoke-test.json
# or pass a path via the SMOBILPAY_SMOKE_CONFIG env var.
ENV SMOBILPAY_SMOKE_CONFIG=/app/smoke-test.json
ENTRYPOINT ["python", "-m", "smoke_test"]
