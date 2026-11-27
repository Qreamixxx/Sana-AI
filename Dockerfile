FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860 \
    SANA_DATA=/app/data \
    EMBED_MODEL=""

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# Hugging Face Spaces run the container as uid 1000: data/ must be writable for it
RUN useradd -m -u 1000 user && mkdir -p /app/data /app/textbooks && chown -R user:user /app/data /app/textbooks
USER user

EXPOSE 7860
# SPACE_HOST is set by Hugging Face (e.g. name-space.hf.space); the app rejects unknown Host headers otherwise
CMD ["sh", "-c", "exec python server.py --allow-host \"${SPACE_HOST:-localhost}\""]
