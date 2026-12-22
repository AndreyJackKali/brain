#!/bin/sh
# What the letta service runs (deploy/compose.yaml) in place of the image's
# own letta/server/startup.sh. The spine shares this container's network
# namespace, and the compose networks reach it, so everything here listens on
# loopback only: upstream's script binds Redis and Postgres to every address,
# Postgres with the password "letta". Redis (Letta runs without it) and the
# OpenTelemetry collector are not started at all.
set -eu

: "${LETTA_SERVER_PASSWORD:?letta: LETTA_SERVER_PASSWORD is not set (deploy/letta.env.example)}"
: "${POSTGRES_PASSWORD:?letta: POSTGRES_PASSWORD is not set (deploy/letta.env.example)}"
# It goes into a URL below, so only characters that need no escaping.
case "$POSTGRES_PASSWORD" in
  *[!A-Za-z0-9]*) echo "letta: POSTGRES_PASSWORD may hold letters and digits only" >&2; exit 1 ;;
esac

# initdb trusts every loopback connection unless told otherwise, and my mind's
# shell is on this loopback: without this any password opens the store.
export POSTGRES_INITDB_ARGS="--auth-host=scram-sha-256"
/usr/local/bin/docker-entrypoint.sh postgres -c listen_addresses=127.0.0.1 &
pg=$!

# First boot: the image's entrypoint runs a socket-only server for its init
# scripts and then restarts it, so wait on TCP, which only the final one has.
n=0
until pg_isready -q -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do
  kill -0 "$pg" 2>/dev/null || { echo "letta: postgres stopped before it was ready" >&2; exit 1; }
  n=$((n + 1))
  [ "$n" -lt 120 ] || { echo "letta: postgres was not ready in 120 s" >&2; exit 1; }
  sleep 1
done

export LETTA_PG_URI="postgresql://$POSTGRES_USER:$POSTGRES_PASSWORD@127.0.0.1:5432/$POSTGRES_DB"
alembic upgrade head

# Not exec: this shell stays the parent of both, so a stop reaches Postgres
# too and it shuts down cleanly, and either one dying ends the container (and
# compose restarts it) rather than leaving half of it up.
letta server --host 127.0.0.1 --port "${LETTA_PORT:-8283}" &
api=$!
stop() {
  trap - TERM INT
  kill -TERM "$api" 2>/dev/null || true
  wait "$api" 2>/dev/null || true
  kill -INT "$pg" 2>/dev/null || true
  wait "$pg" 2>/dev/null || true
}
trap 'stop; exit 0' TERM INT
while kill -0 "$api" 2>/dev/null && kill -0 "$pg" 2>/dev/null; do
  sleep 2 &
  wait $! || true
done
echo "letta: the server or postgres stopped; ending the container" >&2
stop
exit 1
