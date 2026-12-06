#!/bin/sh
# Fetch what testers sent (the Feedback button) and study mode's own improvement notes from the
# server into improvements/server/ (kept out of git: it has testers' names and words), and show
# what is new since the last fetch.
#   deploy/feedback.sh [user@server]      (default: $THEO_SERVER)
set -eu
SERVER="${1:-${THEO_SERVER:-}}"
[ -n "$SERVER" ] || { echo "usage: $0 user@server   (or set THEO_SERVER)" >&2; exit 2; }
cd "$(dirname "$0")/.."
DIR=improvements/server
mkdir -p "$DIR"
for pair in "feedback.md:/opt/theo/deploy/data/feedback.md" "log.md:/opt/theo/deploy/data/improvements/log.md"; do
  name=${pair%%:*}; remote=${pair#*:}
  new="$DIR/$name.new"
  if ! ssh "$SERVER" "sudo cat $remote" > "$new" 2>/dev/null; then
    rm -f "$new"; echo "== $name: nothing on the server yet"; continue
  fi
  label=$([ "$name" = feedback.md ] && echo "Feedback from testers" || echo "Study mode's improvement notes")
  if [ -f "$DIR/$name" ]; then
    added=$(diff "$DIR/$name" "$new" | sed -n 's/^> //p')
  else
    added=$(cat "$new")
  fi
  mv "$new" "$DIR/$name"
  if [ -n "$added" ]; then
    echo "== $label: new since the last fetch"; echo "$added"; echo
  else
    echo "== $label: nothing new ($DIR/$name)"
  fi
done

# The book queue (theo book-queue, nightly on the server): books answers recommend adding, from
# everyone's conversations (titles, topics and counts only).
if ssh "$SERVER" "sudo cat /opt/theo/deploy/data/improvements/book-queue.md" > "$DIR/book-queue.md.new" 2>/dev/null; then
  mv "$DIR/book-queue.md.new" "$DIR/book-queue.md"
  echo "== Book queue: $(grep -m1 '^## To consider' "$DIR/book-queue.md" | sed 's/## //') ($DIR/book-queue.md)"
  sed -n '/^## To consider/,/^<details>/p' "$DIR/book-queue.md" | grep '^| [0-9]' | head -5
else
  rm -f "$DIR/book-queue.md.new"; echo "== Book queue: not made on the server yet"
fi
