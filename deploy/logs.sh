#!/bin/sh
# Follow Theo's log on the server (Ctrl-C to stop; Theo keeps running).
#   deploy/logs.sh [user@server]          (default: $THEO_SERVER)
set -eu
SERVER="${1:-${THEO_SERVER:-}}"
[ -n "$SERVER" ] || { echo "usage: $0 user@server   (or set THEO_SERVER)" >&2; exit 2; }
ssh -t "$SERVER" "cd /opt/theo/deploy && sudo docker compose logs -f --tail 50 theo"
