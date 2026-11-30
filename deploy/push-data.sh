#!/bin/sh
# Copy the library (the index and its vectors) from this machine to the server's data volume.
#   deploy/push-data.sh ubuntu@SERVER        (then, on the server: docker compose restart theo)
# The texts and data/books/ stay here: Theo reads only the index.
set -eu
[ $# -eq 1 ] || { echo "usage: $0 user@server" >&2; exit 2; }
cd "$(dirname "$0")/.."
DEST=/opt/theo/deploy/data
ssh "$1" "sudo mkdir -p $DEST && sudo chown \$(id -u) $DEST"
rsync -avz --progress data/theology.db "$1:$DEST/"
rsync -avz --progress --delete data/vectors/ "$1:$DEST/vectors/"
ssh "$1" "sudo chown -R 1000:1000 $DEST"
echo "Done. On the server: cd /opt/theo/deploy && docker compose restart theo"
