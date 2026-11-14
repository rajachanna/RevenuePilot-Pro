FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd -m -u 10001 app && mkdir -p /data && chown app:app /data
USER app
ENV RP_DB_PATH=/data/revenuepilot.sqlite
EXPOSE 8000
CMD ["uvicorn","revenuepilot.api:app","--host","0.0.0.0","--port","8000"]
