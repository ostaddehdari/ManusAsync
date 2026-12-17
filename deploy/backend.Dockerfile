FROM python:3.12.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
COPY pyproject.toml /app/
COPY src /app/src
RUN pip install --no-cache-dir -r backend/requirements.txt && pip install --no-cache-dir .
COPY backend /app/backend
RUN useradd --system --uid 10001 --create-home manus && mkdir -p /app/private-artifacts && chown -R manus:manus /app/private-artifacts
USER manus
WORKDIR /app/backend
EXPOSE 8000
CMD ["gunicorn","config.wsgi:application","--bind","0.0.0.0:8000","--workers","2","--threads","4","--timeout","120","--access-logfile","-","--access-logformat","%(h)s %(m)s %(U)s %(s)s %(L)s"]
