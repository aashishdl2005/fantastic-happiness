#!/bin/sh
set -eu
exec rq worker clipforge --url "${REDIS_URL:-redis://redis:6379/0}" --with-scheduler
