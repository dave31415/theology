#!/bin/sh
# Publish the library built here as a release in the library's bucket, then have the server pull
# it. Run after `uv run st ingest …` / `uv run st index` here, once you like the result.
#   deploy/push-data.sh [user@server]            publish, then the server pulls   (default: $THEO_SERVER)
#   deploy/push-data.sh --s3-only                publish only; deploy/pull-data.sh later
#   deploy/push-data.sh --force …                publish although the live release isn't the one this
#                                                library was built on (what that release added is dropped)
#   deploy/push-data.sh --direct [user@server]   the old way: rsync the index and vectors straight to
#                                                the server, no bucket (a fallback while the bucket is new)
# A release is the index, its vectors, and the texts and books it was built from (texts/,
# data/books/): only files the bucket doesn't have are uploaded. The bucket is $ST_LIBRARY_STORE
# (s3://BUCKET; deploy/README.md). Two machines publishing at once: one wins, the other is told to
# pull, rebuild and publish again. The server only ever takes the index and vectors.
set -eu
S3_ONLY=""; DIRECT=""; FORCE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --s3-only) S3_ONLY=1 ;;
    --direct) DIRECT=1 ;;
    --force) FORCE=--force ;;
    -*) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
    *) break ;;
  esac
  shift
done
SERVER="${1:-${THEO_SERVER:-}}"
[ -n "$S3_ONLY" ] || [ -n "$SERVER" ] ||
  { echo "usage: $0 [--s3-only] [--force] [--direct] user@server   (or set THEO_SERVER)" >&2; exit 2; }
cd "$(dirname "$0")/.."

if [ -n "$DIRECT" ]; then
  [ -z "$S3_ONLY" ] || { echo "--direct and --s3-only don't go together." >&2; exit 2; }
  DEST=/opt/theo/deploy/data
  # The vectors must belong to this index build, or the server's search falls back to keywords only
  # (`st index --no-vectors` makes a new build without them).
  uv run --quiet python -c "import sys; from st.index import vectors; from st.settings import load; sys.exit(0 if vectors.available(load().index_db) else 1)" || {
    echo "The vectors are out of date with the index: run \`uv run st index\` first." >&2; exit 1; }
  ssh "$SERVER" "sudo mkdir -p $DEST && sudo chown \$(id -u) $DEST"
  rsync -avz --progress data/theology.db "$SERVER:$DEST/"
  rsync -avz --progress --delete data/vectors/ "$SERVER:$DEST/vectors/"
  ssh "$SERVER" "sudo chown -R 1000:1000 $DEST && cd /opt/theo/deploy && \
    if sudo docker compose ps --services --status running | grep -qx theo; then sudo docker compose restart theo; fi"
  echo "Done: the server has the new library (copied directly; the bucket doesn't have it)."
  exit 0
fi

# Publishing checks the vectors too, and refuses a library the live release wasn't built into.
# shellcheck disable=SC2086
uv run --quiet python -m st.release publish $FORCE
if [ -n "$S3_ONLY" ]; then
  echo "Published only. The server keeps its library until: deploy/pull-data.sh"
  exit 0
fi
exec deploy/pull-data.sh "$SERVER"
