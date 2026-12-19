#!/bin/sh
# Nightly backup of what exists only on the server: accounts and settings (app.db), the usage log
# (usage.db), readers' journals (journal.db), saved conversations, the agent's transcripts (claude/), feedback and the book queue.
# Not the library (theology.db, vectors): it is built on the owner's machine and kept there.
#
# Runs on the server as root (deploy/backup.cron). Each night's copy is encrypted to the public key
# in deploy/backup-recipient.txt, so the server can make backups but not read them; the private key
# is the owner's (LastPass, ~/.config/theo/backup-key.txt). Uploaded to the bucket named in
# /etc/theo-backup/aws.env (put there by deploy/backup-key.sh) as backups/theo-YYYY-MM-DD.tar.zst.age;
# copies older than KEEP_DAYS are deleted. Restore: deploy/README.md.
set -eu
CONF=/etc/theo-backup/aws.env
DEPLOY=/opt/theo/deploy
DATA=$DEPLOY/data
KEEP_DAYS=30

[ -r "$CONF" ] || { echo "No $CONF: run deploy/backup-key.sh from the owner's machine first." >&2; exit 1; }
set -a; . "$CONF"; set +a
: "${THEO_BUCKET:?THEO_BUCKET missing from $CONF}"
RECIPIENT=$(grep -v '^#' "$DEPLOY/backup-recipient.txt" | grep . | head -1)

day=$(date -u +%F)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/data"

# SQLite's backup API gives a consistent copy even while Theo is writing.
for db in app.db usage.db journal.db; do
  [ -f "$DATA/$db" ] && python3 -c '
import sqlite3, sys
src, dst = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
src.backup(dst); dst.close(); src.close()' "$DATA/$db" "$tmp/data/$db"
done
for f in conversations claude improvements feedback.md; do
  [ -e "$DATA/$f" ] && cp -a "$DATA/$f" "$tmp/data/"
done

name="theo-$day.tar.zst.age"
tar -C "$tmp" -cf - data | zstd -q -19 -T0 | age -r "$RECIPIENT" > "$tmp/$name"

aws() { docker run --rm --env-file "$CONF" -v "$tmp:/work" -w /work amazon/aws-cli "$@"; }
aws s3 cp "$name" "s3://$THEO_BUCKET/backups/$name" --only-show-errors

# Keep KEEP_DAYS days: names sort by date, so compare them as strings.
cutoff="theo-$(date -u -d "-$KEEP_DAYS days" +%F)"
aws s3 ls "s3://$THEO_BUCKET/backups/" | awk '{print $4}' | grep '^theo-' | while read -r old; do
  if [ "$old" \< "$cutoff" ]; then aws s3 rm "s3://$THEO_BUCKET/backups/$old" --only-show-errors; fi
done

echo "$(date -u '+%F %T') backed up $name ($(du -h "$tmp/$name" | cut -f1))"
