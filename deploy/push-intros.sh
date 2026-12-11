#!/bin/sh
# Copy the introductions to the books of the Bible (written here with `theo intros write`) from
# this machine's data/app.db to the server's. Books already written on the server are kept as they
# are; give --replace to overwrite them with this machine's.
#   deploy/push-intros.sh [--replace] [user@server]     (default: $THEO_SERVER)
# Run after deploy/update.sh has put the code that has them on the server.
set -eu
REPLACE=""
if [ "${1:-}" = "--replace" ]; then REPLACE="--replace"; shift; fi
SERVER="${1:-${THEO_SERVER:-}}"
[ -n "$SERVER" ] || { echo "usage: $0 [--replace] user@server   (or set THEO_SERVER)" >&2; exit 2; }
cd "$(dirname "$0")/.."
FILE=$(mktemp -t theo-intros)
trap 'rm -f "$FILE"' EXIT
uv run --quiet theo intros export "$FILE"
DEST=/opt/theo/deploy/data            # /data inside Theo's container
rsync -az "$FILE" "$SERVER:/tmp/theo-intros.json"
ssh "$SERVER" "sudo install -o 1000 -g 1000 -m 600 /tmp/theo-intros.json $DEST/intros.json && rm -f /tmp/theo-intros.json && \
  cd /opt/theo/deploy && sudo docker compose exec -T theo uv run theo intros import /data/intros.json $REPLACE </dev/null; \
  status=\$?; sudo rm -f $DEST/intros.json; exit \$status"
echo "Done: the server has the introductions (deploy/theo.sh intros list to see them)."
