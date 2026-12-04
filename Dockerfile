
FROM python:3.11.11-slim@sha256:081075da77b2b55c23c088251026fb69a7b2bf92471e491ff5fd75c192fd38e5

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements-lock.txt .

RUN python -m pip install --no-cache-dir -r requirements-lock.txt \
    && python -m pip check

COPY . .

# Run validation during image build
RUN python -m pytest -q \
    && python -m benchmarks.evaluate_policies \
    && python -m benchmarks.evaluate_policies \
       --dataset sample_data/heldout_adversarial.json
# Create a non-root runtime user
RUN mkdir -p /app/data \
    && useradd --system --uid 10001 appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

CMD ["uvicorn", "src.voiceguard.main:app", "--host", "0.0.0.0", "--port", "8000"]
