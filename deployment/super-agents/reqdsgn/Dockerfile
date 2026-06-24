# --- build stage ---
FROM python:3.12-slim AS builder
WORKDIR /build
RUN pip install --upgrade pip --no-cache-dir
COPY requirements.txt ./
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# --- runtime stage ---
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
RUN addgroup --system app && adduser --system --ingroup app app
WORKDIR /app
COPY --from=builder /install /usr/local
COPY . .
ENV PYTHONUNBUFFERED=1
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -fsS http://localhost:8080/health || exit 1
USER app
CMD ["python", "-m", "uvicorn", "super_agent:app", "--host", "0.0.0.0", "--port", "8080"]
