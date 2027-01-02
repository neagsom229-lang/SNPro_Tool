#!/bin/sh
set -e

ROLE="${ROLE:-combined}"
# supervisord.conf binds gunicorn to %(ENV_PORT)s; give it a sane default so
# `docker compose up` works without an explicit PORT.
export PORT="${PORT:-5000}"
export CELERY_CONCURRENCY="${CELERY_CONCURRENCY:-2}"

run_migrations() {
  echo "Running database migrations..."
  flask db upgrade
}

case "$ROLE" in
  combined)
    run_migrations
    exec supervisord -c /etc/supervisor/conf.d/supervisord.conf
    ;;
  web)
    run_migrations
    exec gunicorn run:app --bind 0.0.0.0:"$PORT" --workers 1 --threads 4 --timeout 120
    ;;
  worker)
    exec celery -A celery_worker.celery worker -Q heavy,light,whisper --concurrency="$CELERY_CONCURRENCY" --loglevel=info
    ;;
  worker_light)
    exec celery -A celery_worker.celery worker -Q light --concurrency="${CELERY_CONCURRENCY}" --loglevel=info
    ;;
  worker_heavy)
    exec celery -A celery_worker.celery worker -Q heavy --concurrency="${CELERY_CONCURRENCY}" --loglevel=info
    ;;
  worker_whisper)
    exec celery -A celery_worker.celery worker -Q whisper --concurrency="${CELERY_CONCURRENCY}" --loglevel=info
    ;;
  beat)
    exec celery -A celery_worker.celery beat --loglevel=info
    ;;
  *)
    echo "Unknown ROLE: $ROLE" >&2
    exit 1
    ;;
esac