# Lightweight Python 3.13 slim image for VeritasOps (optional deployment asset)
# Runs Streamlit UI standalone or FastAPI service without local ML/GPU weights.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EXECUTION_MODE=mock \
    DEPLOYMENT_TARGET=cloud \
    VECTOR_STORE=memory/mock \
    RERANKER_PROVIDER=none

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config/ ./config/
COPY src/ ./src/
COPY app.py .
COPY data/ ./data/

# Expose Streamlit (7860 for Hugging Face Spaces) and FastAPI (8000)
EXPOSE 7860 8000

CMD ["streamlit", "run", "app.py", "--server.port=7860", "--server.address=0.0.0.0"]
