#!/bin/sh
# Deploy a commit from GitHub to the server: check it passed CI, check it out, rebuild and restart
# Theo, and check the site answers.
#   deploy/update.sh [--to COMMIT] [user@server]     (server default: $THEO_SERVER)
# Without --to, the latest main on GitHub. --to deploys an earlier commit of main (a rollback);
# a later plain update.sh goes back to the latest. Only a commit whose CI run (.github/workflows/
# ci.yml) passed is deployed: one still running is waited for; one that failed, or has no run, is
# refused. Accounts, conversations and the library stay as they are (they live on the data volume).
set -eu
TO=""
if [ "${1:-}" = "--to" ]; then
  [ -n "${2:-}" ] || { echo "usage: $0 [--to COMMIT] [user@server]" >&2; exit 2; }
  TO="$2"; shift 2
fi
SERVER="${1:-${THEO_SERVER:-}}"
[ -n "$SERVER" ] || { echo "usage: $0 [--to COMMIT] user@server   (or set THEO_SERVER)" >&2; exit 2; }
cd "$(dirname "$0")/.."

# The server builds what is on GitHub, so warn about work that isn't there yet.
git fetch -q origin main
if [ -z "$TO" ]; then
  [ -z "$(git status --porcelain --untracked-files=no)" ] || echo "Note: you have uncommitted changes; they won't be deployed."
  ahead=$(git rev-list --count origin/main..main 2>/dev/null || echo 0)
  [ "$ahead" = 0 ] || echo "Note: main has $ahead commit(s) not pushed to GitHub; they won't be deployed."
fi
sha=$(git rev-parse --verify -q "${TO:-origin/main}^{commit}") || { echo "No such commit: $TO" >&2; exit 1; }
git merge-base --is-ancestor "$sha" origin/main ||
  { echo "$(git rev-parse --short "$sha") isn't on GitHub's main, so it can't be deployed." >&2; exit 1; }
short=$(git rev-parse --short "$sha")

# CI must have passed on this exact commit.
waited=0
while :; do
  run=$(gh run list --commit "$sha" --workflow ci.yml -L 1 --json databaseId,status,conclusion,url \
        -q '.[] | "\(.databaseId) \(.status) \(.conclusion) \(.url)"' 2>/dev/null || true)
  if [ -z "$run" ]; then
    # Just pushed: GitHub takes a few seconds to start the run. After a minute, there isn't one.
    [ "$waited" -lt 60 ] || { echo "Not deployed: CI never ran on $short." >&2; exit 1; }
    [ "$waited" -gt 0 ] || echo "Waiting for CI to start on $short …"
    sleep 10; waited=$((waited + 10)); continue
  fi
  set -- $run
  [ "$2" = completed ] && break
  [ "$waited" -gt 0 ] || echo "CI is still running on $short; waiting for it …"
  [ "$waited" -lt 900 ] || { echo "Not deployed: CI on $short didn't finish within 15 minutes ($4)." >&2; exit 1; }
  sleep 10; waited=$((waited + 10))
done
if [ "$3" != success ]; then
  echo "Not deployed: CI $3 on $short. Fix it and push, or deploy a commit that passed (--to COMMIT)." >&2
  gh run view "$1" --json jobs -q '.jobs[] | select(.conclusion != "success") | "  \(.name): \(.conclusion)"' >&2 || true
  echo "  $4" >&2
  exit 1
fi
echo "CI passed on $short."

# What's new: show the lines about to reach testers, and stop if the app changed without one.
deployed=$(ssh "$SERVER" "sudo git -C /opt/theo rev-parse HEAD" 2>/dev/null || true)
if [ -n "$deployed" ] && git cat-file -e "$deployed" 2>/dev/null; then
  changed=$(git diff --name-only "$deployed" "$sha")
  news=$(git diff "$deployed" "$sha" -- web/src/whatsNew.ts | sed -n 's/^+ *"\(.*\)",\{0,1\}$/  - \1/p')
  if [ -n "$news" ]; then
    echo "What's new, going live:"; echo "$news"
  elif echo "$changed" | grep '^web/src/' | grep -qv '^web/src/test/'; then
    printf "The app changed but What's new (web/src/whatsNew.ts) has no new entry. Deploy anyway? (y/N) "
    read -r answer
    case "$answer" in y|Y|yes) ;; *) echo "Not deployed."; exit 1 ;; esac
  fi
fi
echo "Deploying $short to $SERVER …"

# On the server: that commit, built and (if it changed) restarted; then Theo must answer a real
# request (the library loads) within 2 minutes. A deploy that changes nothing in the image leaves
# the running Theo as it is, so this asks Theo, rather than waiting for a restart in its log.
# The script comes on stdin (sh -s), so the commands in it are given none (</dev/null).
ssh "$SERVER" sudo sh -s "$sha" <<'EOF'
set -e
cd /opt/theo
git fetch -q origin
git -c advice.detachedHead=false checkout -q --detach "$1"
cd deploy && docker compose up -d --build theo </dev/null
echo; echo Waiting for Theo to answer …
for i in $(seq 1 40); do
  if docker compose exec -T theo python3 -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/library/public', timeout=5).read()" </dev/null >/dev/null 2>&1; then
    echo "Theo is running $(git rev-parse --short HEAD), and the library answers."
    # Topics this library or this code has no prepared answer for, worked out in the background.
    docker compose exec -d -T theo uv run theo prepare-topics </dev/null || echo "(Topics not prepared: run deploy/theo.sh prepare-topics.)"
    exit 0
  fi
  sleep 3
done
echo "Theo didn't answer within 2 minutes (GET /api/library/public). Recent log:"
docker compose logs --tail 30 theo
exit 1
EOF
