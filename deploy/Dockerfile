FROM python:3.12-slim
RUN pip install --no-cache-dir "starlette>=0.40,<2" "uvicorn>=0.30,<1" "httpx>=0.27,<1" "asyncpg>=0.29,<1"
WORKDIR /app
COPY src/gaia /app/src/gaia
USER nobody
CMD ["python", "-m", "src.gaia.app", "serve"]
