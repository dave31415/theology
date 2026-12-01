#!/bin/sh
# Run the production setup on this machine before deploying: the same Docker image the server
# builds (from this working copy, uncommitted changes included), with sign-in on, at
# http://localhost:8767. Its data lives in .local-prod/ (accounts, conversations, caches), with a
# copy of the library kept in step with data/.
#
#   deploy/local.sh          build and (re)start it
#   deploy/local.sh logs     follow its log (Ctrl-C stops watching)
#   deploy/local.sh theo …   run a theo command inside it, e.g. theo user add NAME --owner
#   deploy/local.sh stop     stop it
#
# Answers need an API key: put ANTHROPIC_API_KEY=... (a workspace key, as on the server) in
# deploy/local.env, which git ignores. Everything else works without one.
set -eu
cd "$(dirname "$0")/.."
NAME=theo-local
PORT=8767
DATA="$PWD/.local-prod"

case "${1:-up}" in
  stop)
    docker rm -f "$NAME" >/dev/null 2>&1 && echo "Stopped." || echo "It wasn't running."
    exit 0 ;;
  logs)
    exec docker logs -f --tail 50 "$NAME" ;;
  theo)
    shift
    if [ -t 0 ]; then TTY=-it; else TTY=-i; fi    # a terminal for password prompts, when there is one
    exec docker exec $TTY "$NAME" uv run theo "$@" ;;
  up) ;;
  *)
    sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac

[ -f data/theology.db ] || { echo "No data/theology.db here: run uv run st index first." >&2; exit 1; }
echo "Building the image from this working copy …"
docker build -q -t theo:local . >/dev/null

echo "Copying the library into .local-prod/ (only what changed) …"
mkdir -p "$DATA/vectors"
rsync -a data/theology.db "$DATA/"
rsync -a --delete data/vectors/ "$DATA/vectors/"

ENV_ARGS=""
if [ -f deploy/local.env ]; then
  ENV_ARGS="--env-file deploy/local.env"
else
  echo "Note: no deploy/local.env, so no API key: everything works except answers."
fi

docker rm -f "$NAME" >/dev/null 2>&1 || true
# shellcheck disable=SC2086
docker run -d --name "$NAME" -p "127.0.0.1:$PORT:8000" -v "$DATA:/data" $ENV_ARGS \
  -e THEO_PUBLIC_URL="http://localhost:$PORT" -e THEO_FEEDBACK_FILE=/data/feedback.md theo:local >/dev/null

printf "Starting "
for _ in $(seq 1 60); do
  if curl -s -o /dev/null "http://localhost:$PORT/api/me"; then
    echo " ready: http://localhost:$PORT"
    if [ -z "$(docker exec "$NAME" uv run theo user list 2>/dev/null)" ]; then
      echo "No account yet. Create yours (asks for a password):"
      echo "  deploy/local.sh theo user add YOUR_USERNAME --owner"
    fi
    exit 0
  fi
  printf "."; sleep 1
done
echo; echo "It didn't start within a minute. Its log:"; docker logs --tail 30 "$NAME"; exit 1
