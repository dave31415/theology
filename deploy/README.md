# Deploying Theo

One small Linux server runs two containers: Theo (the app and its study agent) and Caddy, which
serves it over HTTPS with a free Let's Encrypt certificate. The library index is copied up from
your machine; accounts, conversations and caches live in `deploy/data/` on the server.

## What you need

- A server: Ubuntu 24.04, **8 GB of memory** (each chat runs its own Claude Code process), 40 GB
  of disk. Turn on the provider's backups.
- A domain name you control, for an address like `theo.example.com`.
- An Anthropic API key, ideally in its own Console workspace with a monthly spending limit.

## First time

1. **DNS.** Add an `A` record for the subdomain (`theo`) pointing at the server's IP address.
   Wait until `dig +short theo.example.com` prints that address.
2. **The server.** Log in as root and run:

   ```sh
   curl -fsSL https://get.docker.com | sh
   ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
   git clone https://github.com/dave31415/theology.git /opt/theo
   cd /opt/theo/deploy
   cp theo.env.example theo.env && chmod 600 theo.env
   nano theo.env                              # the API key and the public address
   echo "THEO_DOMAIN=theo.example.com" > .env
   ```

3. **The library.** On your own machine, from the repository:

   ```sh
   deploy/push-data.sh root@SERVER_IP         # about 1.6 GB the first time
   ```

4. **Start it**, on the server:

   ```sh
   cd /opt/theo/deploy && docker compose up -d --build
   docker compose exec -it theo uv run theo user add YOUR_USERNAME --name "Your Name" --owner
   ```

   Open `https://theo.example.com` and sign in. **Invite a friend…** in the sidebar makes an
   invitation link to send them (one use, valid for 14 days).

## Afterwards

- **New code:** `cd /opt/theo && git pull && cd deploy && docker compose up -d --build`
- **New or changed books:** run `st ingest`/`st index` here, then `deploy/push-data.sh` and
  `docker compose restart theo` there.
- **Accounts:** `docker compose exec -it theo uv run theo user list` (also `password NAME`,
  `disable NAME`, `disable NAME --enable`).
- **Logs:** `docker compose logs -f theo`
- **Feedback** from friends: `deploy/data/feedback.md` on the server.
- **What to back up:** `deploy/data/` except `theology.db` and `vectors/` (which you can push
  again): `app.db` (accounts), `conversations/`, `claude/` (to continue conversations),
  `usage.db`, `llm_cache.db`, `feedback.md`.

## Who sees what

Friends see every work whose licence allows it (`serve_to_others` in `catalog.yaml`); the owner's
own copies of copyrighted works stay with the owner, and the 1647 Westminster text stands in for
the PCA's. Friends get plain-language answers without technical details, and
`THEO_DAILY_QUESTIONS` questions a day (default 15).
