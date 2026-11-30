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
ssh "$SERVER" "sudo mkdir -p $DEST && sudo chown \$(id -u) $DEST"
rsync -avz --progress data/theology.db "$SERVER:$DEST/"
rsync -avz --progress --delete data/vectors/ "$SERVER:$DEST/vectors/"
ssh "$SERVER" "sudo chown -R 1000:1000 $DEST && cd /opt/theo/deploy && \
  if sudo docker compose ps --services --status running | grep -qx theo; then sudo docker compose restart theo; fi"
echo "Done: the server has the new library."
