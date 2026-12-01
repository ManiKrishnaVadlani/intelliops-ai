FROM python:3.13-slim
WORKDIR /srv/intelliops
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements-core.txt .
RUN pip install --no-cache-dir -r requirements-core.txt
ARG INSTALL_AI=false
COPY requirements-agent.txt requirements-embeddings.txt ./
RUN if [ "$INSTALL_AI" = "true" ]; then pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu && pip install --no-cache-dir -r requirements-embeddings.txt -r requirements-agent.txt; fi
ENV OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
COPY backend backend
COPY app app
COPY alembic.ini .
COPY evaluation/forecast_results.json evaluation/forecast_results.json
RUN useradd --create-home appuser && install -d -o appuser -g appuser /home/appuser/models
USER appuser
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
