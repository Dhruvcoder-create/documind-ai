# Production-ready Dockerfile for FastAPI + FAISS + PyTorch CPU
FROM python:3.10-slim

WORKDIR /workspace

# Install system utilities. libgomp1 is critically required by FAISS for OpenMP multi-threading.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency configuration
COPY requirements.txt .

# Install python libraries. Sentence Transformers automatically pulls PyTorch CPU edition.
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Pre-cache Sentence Transformer model weights (all-MiniLM-L6-v2) during build
# to speed up first query response times on container startup.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# Copy application codes
COPY . .

# Expose FastAPI listening port
EXPOSE 8000

# Run uvicorn server
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
