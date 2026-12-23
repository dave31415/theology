#!/bin/sh
# Bring a machine's library to a release in the library's bucket: the live one, or a named one.
#   deploy/pull-data.sh [--to RELEASE] [user@server]     the server pulls   (default: $THEO_SERVER)
#   deploy/pull-data.sh --here [--to RELEASE] [--replace]   this machine pulls
#   deploy/pull-data.sh --local [--to RELEASE]           the copy deploy/local.sh runs pulls, as the
#                                                        server would: a rehearsal
# The server takes the index and vectors only: downloaded beside the live copy, checked against the
# release's checksums, swapped in; then Theo is restarted and must answer a real request. A failed
# or corrupt download changes nothing. --to RELEASE is the rollback (`uv run python -m st.release
# status` lists the releases). The server's read-only key is in /etc/theo-library/aws.env
# (deploy/library-key.sh), and its Theo must already have this code (deploy/update.sh).
#
# --here is for a development machine: first setup, or catching up after someone else published.
# It also brings the texts and books (texts/, data/books/), merged with what is here. An index
# built here and not published is left alone unless --replace.
set -eu
WHERE=server; TO=""; REPLACE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --here) WHERE=here ;;
    --local) WHERE=local ;;
    --replace) REPLACE=--replace ;;
    --to) [ -n "${2:-}" ] || { echo "--to needs a release" >&2; exit 2; }; TO="$2"; shift ;;
    -*) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
    *) break ;;
  esac
  shift
done
# A release ID is letters, digits and hyphens (20261214T180253Z-428016): it goes into a command line.
case "$TO" in *[!A-Za-z0-9-]*) echo "Not a release ID: $TO" >&2; exit 2 ;; esac
cd "$(dirname "$0")/.."

if [ "$WHERE" = here ]; then
  # shellcheck disable=SC2086
  exec uv run --quiet python -m st.release pull ${TO:+--to "$TO"} $REPLACE
fi

if [ "$WHERE" = local ]; then
  NAME=theo-local; PORT=8767; DATA="$PWD/.local-prod"
  STORE="${ST_LIBRARY_STORE:-}"
  [ -n "$STORE" ] || { echo "Set ST_LIBRARY_STORE (s3://BUCKET, or a folder) first." >&2; exit 2; }
  docker image inspect theo:local >/dev/null 2>&1 || { echo "No theo:local image yet: run deploy/local.sh first." >&2; exit 1; }
  mkdir -p "$DATA"
  case "$STORE" in
    s3://*)     # this machine's AWS credentials: the environment's, or ~/.aws
      set -- -e ST_LIBRARY_STORE="$STORE" -e AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY -e AWS_SESSION_TOKEN \
             -e AWS_DEFAULT_REGION -e AWS_REGION -e AWS_PROFILE
      [ ! -d "$HOME/.aws" ] || set -- "$@" -v "$HOME/.aws:/home/theo/.aws:ro" ;;
    *)          # a folder standing in for the bucket
      set -- -e ST_LIBRARY_STORE=/store -v "$(cd "$STORE" && pwd):/store:ro" ;;
  esac
  before=$(ls -li "$DATA/theology.db" "$DATA/vectors" 2>/dev/null || true)     # to tell if the pull changed them
  docker run --rm -v "$DATA:/data" "$@" theo:local \
    uv run --quiet python -m st.release pull --index-only --replace ${TO:+--to "$TO"}
  if ! docker ps --format '{{.Names}}' | grep -qx "$NAME"; then
    echo "The local copy isn't running (deploy/local.sh starts it; note that it copies data/ over .local-prod/ first)."
    exit 0
  fi
  [ "$before" != "$(ls -li "$DATA/theology.db" "$DATA/vectors")" ] || { echo "Nothing changed: Theo was left running."; exit 0; }
  docker restart "$NAME" >/dev/null
  printf "Restarting "
  for _ in $(seq 1 60); do
    if curl -sf -o /dev/null "http://localhost:$PORT/api/library/public"; then
      echo " the library answers: http://localhost:$PORT"; exit 0
    fi
    printf "."; sleep 1
  done
  echo; echo "It didn't answer within a minute. Its log:"; docker logs --tail 30 "$NAME"; exit 1
fi

SERVER="${1:-${THEO_SERVER:-}}"
[ -n "$SERVER" ] || { echo "usage: $0 [--to RELEASE] user@server   (or set THEO_SERVER)" >&2; exit 2; }
echo "The server ($SERVER) is pulling ${TO:-the live release} …"
# The script comes on stdin (sh -s), so the commands in it are given none (</dev/null).
ssh "$SERVER" sudo sh -s -- "$TO" <<'EOF'
set -e
CONF=/etc/theo-library/aws.env
[ -r "$CONF" ] || { echo "No $CONF on the server: run deploy/library-key.sh first (deploy/README.md)." >&2; exit 1; }
set -a; . "$CONF"; set +a
cd /opt/theo/deploy
mkdir -p data && chown 1000:1000 data
# In a container of Theo's own image, beside the running one: it has the code, and writes the files
# as Theo's user. The running Theo keeps reading the old files until it is restarted.
before=$(ls -li data/theology.db data/vectors 2>/dev/null || true)      # to tell if the pull changed them
docker compose run --rm --no-deps -T \
  -e AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY -e AWS_DEFAULT_REGION -e ST_LIBRARY_STORE \
  theo uv run --quiet python -m st.release pull --index-only --replace ${1:+--to "$1"} </dev/null
if ! docker compose ps --services --status running </dev/null | grep -qx theo; then
  echo "Theo isn't running, so it wasn't restarted: it will use this library when it starts."
  exit 0
fi
[ "$before" != "$(ls -li data/theology.db data/vectors)" ] || { echo "Nothing changed: Theo was left running."; exit 0; }
docker compose restart theo </dev/null
echo; echo Waiting for Theo to answer …
for i in $(seq 1 40); do
  if docker compose exec -T theo python3 -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/library/public', timeout=5).read()" </dev/null >/dev/null 2>&1; then
    echo "Theo is running, and the library answers."
    # Topics this library or this code has no prepared answer for, worked out in the background.
    docker compose exec -d -T theo uv run theo prepare-topics </dev/null || echo "(Topics not prepared: run deploy/theo.sh prepare-topics.)"
    exit 0
  fi
  sleep 3
done
echo "Theo didn't answer within 2 minutes (GET /api/library/public). Recent log:"
docker compose logs --tail 30 theo
echo "To go back: deploy/pull-data.sh --to RELEASE (the release it had is named above)."
exit 1
EOF
