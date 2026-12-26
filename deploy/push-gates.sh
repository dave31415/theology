#!/bin/sh
# Copy the private wording of Theo's gates (theo.words) to the server and restart Theo to use it. It is
# kept in a private repository, not in this one, which is public.
#   deploy/push-gates.sh [FILE] [user@server]     (default: ../theology-private/gates.yaml, $THEO_SERVER)
# Answers being written are cut short by the restart. Before a first deploy of the gates, run this first.
set -eu
cd "$(dirname "$0")/.."
FILE="${1:-../theology-private/gates.yaml}"
SERVER="${2:-${THEO_SERVER:-}}"
[ -f "$FILE" ] || { echo "No such file: $FILE" >&2; exit 2; }
[ -n "$SERVER" ] || { echo "usage: $0 [FILE] user@server   (or set THEO_SERVER)" >&2; exit 2; }
uv run --quiet python -c "import sys; from pathlib import Path; from theo import words; sys.exit(not words.load(Path(sys.argv[1])).private)" "$FILE" ||
  { echo "Not copied: $FILE can't be read as the gates' wording." >&2; exit 1; }
ssh "$SERVER" "umask 077 && cat > /tmp/theo-gates.yaml && \
  sudo install -o 1000 -g 1000 -m 600 /tmp/theo-gates.yaml /opt/theo/deploy/data/gates.yaml && rm -f /tmp/theo-gates.yaml && \
  cd /opt/theo/deploy && sudo docker compose restart theo </dev/null" < "$FILE"
echo "Done: Theo has restarted with its own wording (Admin › Settings no longer mentions stand-ins)."
