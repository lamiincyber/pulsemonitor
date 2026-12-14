FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Never run application code as root inside the container.
RUN useradd --create-home --uid 10001 pulse && chown -R pulse /app
USER pulse

# Platforms such as Render or Railway pass the port to listen on in $PORT; locally it is 8000.
EXPOSE 8000
# X-Forwarded-For is only trusted from FORWARDED_ALLOW_IPS (the reverse proxy's network).
# Trusting '*' would let any client spoof its IP and bypass the per-IP rate limits.
ENV FORWARDED_ALLOW_IPS=127.0.0.1
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port \"${PORT:-8000}\" --proxy-headers --forwarded-allow-ips \"$FORWARDED_ALLOW_IPS\""]
