#!/bin/sh
# Give the server the bucket's access key, for the nightly backup (deploy/backup.sh). Asks for the
# bucket, region, key ID and secret here and sends them over ssh into a root-only file on the
# server (/etc/theo-backup/aws.env); nothing is saved on this machine. Then lists the bucket to
# check the key works. Run it again to change the key.
#   deploy/backup-key.sh [user@server]     (default: $THEO_SERVER)
set -eu
SERVER="${1:-${THEO_SERVER:-}}"
[ -n "$SERVER" ] || { echo "usage: $0 user@server   (or set THEO_SERVER)" >&2; exit 2; }

printf "Bucket name: "; read -r bucket
printf "Region [us-east-1]: "; read -r region; region=${region:-us-east-1}
printf "Access key ID (20 characters, starts AKIA): "; read -r id
case "$id" in AKIA????????????????) ;; *) echo "That key ID is ${#id} characters; it should be 20, starting AKIA. Run this again." >&2; exit 1 ;; esac
if command -v pbpaste >/dev/null; then
  # On a Mac, read the secret from the clipboard: nothing to paste into a prompt that shows nothing.
  printf "Copy the secret access key (e.g. in LastPass), then press Enter: "; read -r _
  secret=$(pbpaste | tr -d ' \t\r\n')
  printf '' | pbcopy                      # don't leave the secret on the clipboard
else
  stty -echo; printf "Secret access key (not shown; paste once, then Enter): "; read -r secret; stty echo; echo
fi
# An AWS secret is 40 characters; pasting twice (nothing shows, so it's tempting) makes 80.
[ ${#secret} -eq 40 ] || { echo "That secret is ${#secret} characters; an AWS secret is 40. Run this again and paste it once." >&2; exit 1; }

printf 'AWS_ACCESS_KEY_ID=%s\nAWS_SECRET_ACCESS_KEY=%s\nAWS_DEFAULT_REGION=%s\nTHEO_BUCKET=%s\n' \
  "$id" "$secret" "$region" "$bucket" |
  ssh "$SERVER" 'sudo sh -c "umask 077 && mkdir -p /etc/theo-backup && cat > /etc/theo-backup/aws.env"'

echo "Saved on the server. Checking the key (the first run downloads AWS's tool, ~1 minute) …"
ssh "$SERVER" 'sudo sh -c ". /etc/theo-backup/aws.env && docker run --rm --env-file /etc/theo-backup/aws.env amazon/aws-cli s3 ls s3://\$THEO_BUCKET/ >/dev/null"' \
  && echo "The key works: the server can reach the bucket." \
  || { echo "The server could not list the bucket: check the name, region and key, and run this again." >&2; exit 1; }
