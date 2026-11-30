# Deploying Theo

One small Linux server runs two containers: Theo (the app and its study agent) and Caddy, which
serves it over HTTPS with a free Let's Encrypt certificate. The library index is copied up from
your machine; accounts, conversations and caches live in `deploy/data/` on the server.

## What you need

- A server: Ubuntu 24.04 with **4 GB of memory or more**, 40 GB of disk. Turn on the provider's
  backups. Memory has a fixed ceiling: about 0.5 GB per answer being written (its Claude Code
  process and `st` commands; the vectors are shared) plus about 0.5 GB, and `THEO_MAX_ACTIVE`
  caps the answers at once (4 suits 4 GB, 8 suits 8 GB). Idle chats' processes are shut down
  after 10 minutes and resume from their transcript.
- A domain name you control, for an address like `theo.example.com`.
- An Anthropic API key, ideally in its own Console workspace with a monthly spending limit.

## First time

1. **DNS.** Add an `A` record for the subdomain (`theo`) pointing at the server's IP address.
   Wait until `dig +short theo.example.com` prints that address.
2. **The server.** Log in (`ssh ubuntu@SERVER_IP` on Lightsail, `root@` elsewhere), become root
   with `sudo -i`, and run:

   ```sh
   apt-get update && apt-get install -y unattended-upgrades    # automatic security updates
   curl -fsSL https://get.docker.com | sh
   fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
   echo '/swapfile none swap sw 0 0' >> /etc/fstab        # a backstop if memory runs short
   ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
   git clone https://github.com/dave31415/theology.git /opt/theo
   cd /opt/theo/deploy
   cp theo.env.example theo.env && chmod 600 theo.env
   nano theo.env                              # the API key and the public address
   echo "THEO_DOMAIN=theo.example.com" > .env
   ```

   On Lightsail, also open ports 80 and 443 in the instance's Networking tab, and attach a static IP.

3. **The library.** On your own machine, from the repository:

   ```sh
   deploy/push-data.sh ubuntu@SERVER_IP       # about 1.6 GB the first time (root@ elsewhere)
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
