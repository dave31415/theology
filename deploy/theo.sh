#!/bin/sh
# Run a `theo` command on the server, inside the running app:
#   deploy/theo.sh user list
#   deploy/theo.sh user add NAME --name "Full Name"      (asks for a password)
#   deploy/theo.sh user password NAME
#   deploy/theo.sh user disable NAME        (… --enable to undo)
#   deploy/theo.sh invite --note "Ben"      (or use Invite a friend… in the sidebar)
#   deploy/theo.sh costs --days 30          (API cost by user, purpose, model and day)
#   deploy/theo.sh usage
#   deploy/theo.sh audio fetch              (the Bible reader's recordings the catalog lists, into
#                                            deploy/data/audio/; run after deploy/update.sh adds some)
# The server is $THEO_SERVER (e.g. export THEO_SERVER=ubuntu@1.2.3.4 in your shell profile).
set -eu
[ -n "${THEO_SERVER:-}" ] || { echo "Set THEO_SERVER=user@server first." >&2; exit 2; }
[ $# -gt 0 ] || { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
args=""
for a in "$@"; do args="$args '$(printf %s "$a" | sed "s/'/'\\\\''/g")'"; done
ssh -t "$THEO_SERVER" "cd /opt/theo/deploy && sudo docker compose exec -it theo uv run theo $args"
