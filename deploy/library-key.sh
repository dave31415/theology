#!/bin/sh
# Give the server the read-only key for the library's bucket, so that it can pull releases
# (deploy/pull-data.sh). Asks for the bucket, region, key ID and secret here and sends them over
# ssh into a root-only file on the server (/etc/theo-library/aws.env); nothing is saved on this
# machine. Then asks the bucket which release is live, to check the key works. Run it again to
# change the key. The server's Theo must already have the release code (deploy/update.sh).
#   deploy/library-key.sh [user@server]     (default: $THEO_SERVER)
# This is not the backup's key (deploy/backup-key.sh): that one can write, to a different bucket.
set -eu
SERVER="${1:-${THEO_SERVER:-}}"
[ -n "$SERVER" ] || { echo "usage: $0 user@server   (or set THEO_SERVER)" >&2; exit 2; }

default=${ST_LIBRARY_STORE:-}; default=${default#s3://}
printf "Bucket name%s: " "${default:+ [$default]}"; read -r bucket; bucket=${bucket:-$default}
bucket=${bucket#s3://}
[ -n "$bucket" ] || { echo "No bucket given." >&2; exit 1; }
printf "Region [us-east-1]: "; read -r region; region=${region:-us-east-1}
printf "Access key ID of the read-only user (20 characters, starts AKIA): "; read -r id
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

printf 'AWS_ACCESS_KEY_ID=%s\nAWS_SECRET_ACCESS_KEY=%s\nAWS_DEFAULT_REGION=%s\nST_LIBRARY_STORE=s3://%s\n' \
  "$id" "$secret" "$region" "$bucket" |
  ssh "$SERVER" 'sudo sh -c "umask 077 && mkdir -p /etc/theo-library && cat > /etc/theo-library/aws.env"'

echo "Saved on the server. Checking the key …"
ssh "$SERVER" 'sudo sh -c "set -a; . /etc/theo-library/aws.env; set +a; cd /opt/theo/deploy && docker compose run --rm --no-deps -T \
  -e AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY -e AWS_DEFAULT_REGION -e ST_LIBRARY_STORE \
  theo uv run --quiet python -m st.release status </dev/null"' \
  && echo "The key works: the server can read the bucket." \
  || { echo "The server could not read the bucket: check the name, region and key (and that deploy/update.sh has deployed the release code), and run this again." >&2; exit 1; }
