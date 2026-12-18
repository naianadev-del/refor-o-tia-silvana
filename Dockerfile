FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_ENV=production \
    DJANGO_DEBUG=false \
    PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --system --uid 10001 --create-home app
COPY --chown=app:app . .

RUN DJANGO_ENV=production \
    DJANGO_DEBUG=false \
    DJANGO_SECRET_KEY=build-only-not-a-real-secret \
    DJANGO_ALLOWED_HOSTS=localhost \
    CLOUD_SQL_CONNECTION_NAME=build:region:instance \
    DB_NAME=build \
    DB_USER=build \
    DB_PASSWORD=build \
    GS_BUCKET_NAME=build-only \
    python manage.py collectstatic --noinput \
    && chown -R app:app /app

USER app

EXPOSE 8080

CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8080} --workers 2 --threads 4 --timeout 120 --access-logfile - --error-logfile -"]
