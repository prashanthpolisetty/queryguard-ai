FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production PORT=8000
WORKDIR /srv
COPY requirements-linux.lock .
RUN --mount=from=ghcr.io/astral-sh/uv:0.12.10,source=/uv,target=/bin/uv --mount=type=cache,target=/root/.cache/uv \
    UV_HTTP_TIMEOUT=120 UV_HTTP_RETRIES=6 uv pip install --system --no-deps -r requirements-linux.lock && useradd --system --no-create-home api
COPY app ./app
USER api
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=4s --start-period=40s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/health',timeout=3)"
CMD ["sh","-c","exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --workers 1 --no-access-log --timeout-graceful-shutdown 30"]
