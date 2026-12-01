#!/bin/sh
# Deploy the code on GitHub's main to the server: pull, rebuild and restart Theo.
#   deploy/update.sh [user@server]        (default: $THEO_SERVER)
# Accounts, conversations and the library stay as they are (they live on the data volume).
set -eu
SERVER="${1:-${THEO_SERVER:-}}"
[ -n "$SERVER" ] || { echo "usage: $0 user@server   (or set THEO_SERVER)" >&2; exit 2; }
cd "$(dirname "$0")/.."

# The server builds what is on GitHub, so warn about work that isn't there yet.
git fetch -q origin main
[ -z "$(git status --porcelain --untracked-files=no)" ] || echo "Note: you have uncommitted changes; they won't be deployed."
ahead=$(git rev-list --count origin/main..main 2>/dev/null || echo 0)
[ "$ahead" = 0 ] || echo "Note: main has $ahead commit(s) not pushed to GitHub; they won't be deployed."
# What's new: show the lines about to reach testers, and stop if the app changed without one.
deployed=$(ssh "$SERVER" "sudo git -C /opt/theo rev-parse HEAD" 2>/dev/null || true)
if [ -n "$deployed" ] && git cat-file -e "$deployed" 2>/dev/null; then
  changed=$(git diff --name-only "$deployed" origin/main)
  news=$(git diff "$deployed" origin/main -- web/src/whatsNew.ts | sed -n 's/^+ *"\(.*\)",\{0,1\}$/  - \1/p')
  if [ -n "$news" ]; then
    echo "What's new, going live:"; echo "$news"
  elif echo "$changed" | grep '^web/src/' | grep -qv '^web/src/test/'; then
    printf "The app changed but What's new (web/src/whatsNew.ts) has no new entry. Deploy anyway? (y/N) "
    read -r answer
    case "$answer" in y|Y|yes) ;; *) echo "Not deployed."; exit 1 ;; esac
  fi
fi
echo "Deploying $(git rev-parse --short origin/main) to $SERVER …"

ssh -t "$SERVER" 'sudo sh -c "
  set -e
  cd /opt/theo && git pull --ff-only -q
  cd deploy && docker compose up -d --build theo
  echo; echo Waiting for Theo to start …
  for i in \$(seq 1 60); do
    docker compose logs --since 2m theo 2>&1 | grep -q \"Application startup complete\" && { echo Theo is running.; exit 0; }
    sleep 2
  done
  echo Theo did not report starting within 2 minutes. Recent log:; docker compose logs --tail 30 theo; exit 1
"'
