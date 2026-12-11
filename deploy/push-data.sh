#!/bin/sh
# Copy the library (the index and its vectors) from this machine to the server, then restart
# Theo so it uses them. Run after `uv run st ingest …` / `uv run st index` here.
#   deploy/push-data.sh [user@server]     (default: $THEO_SERVER)
# The texts and data/books/ stay here: Theo reads only the index.
set -eu
SERVER="${1:-${THEO_SERVER:-}}"
[ -n "$SERVER" ] || { echo "usage: $0 user@server   (or set THEO_SERVER)" >&2; exit 2; }
cd "$(dirname "$0")/.."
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
echo "Done: the server has the new library."
