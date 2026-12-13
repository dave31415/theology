# Deploying Theo

One small Linux server runs two containers: Theo (the app and its study agent) and Caddy, which
serves it over HTTPS with a free Let's Encrypt certificate. The library index is copied up from
your machine; accounts, conversations and caches live in `deploy/data/` on the server.

## What you need

- A server: Ubuntu 24.04 with **4 GB of memory or more**, 40 GB of disk. Turn on the provider's
  backups. Memory has a fixed ceiling: about 0.5 GB per answer being written (its Claude Code
  process and `st` commands; the vectors are shared) plus about 0.5 GB, and **Answers at once**
  on the admin page caps them (4 suits 4 GB, 8 suits 8 GB; the default is 5). Idle chats' processes are shut down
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

   Open `https://theo.example.com` and sign in. **Admin › Invite someone** in the sidebar makes an
   invitation link to send them (one use, valid for 14 days).

   **If DNS isn't working yet**, start Theo alone (`docker compose up -d --build theo`), so Caddy
   doesn't ask Let's Encrypt for a certificate it can't get yet, and try it through an SSH tunnel:
   on the server, `docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' deploy-theo-1`
   prints its address (e.g. `172.18.0.2`); on your machine, `ssh -N -L 8001:172.18.0.2:8000 ubuntu@SERVER_IP`,
   then open http://localhost:8001. Once the name resolves, `docker compose up -d` starts Caddy.

## Day to day: the scripts

Run these on your own machine, from the repository. Each takes the server as its first argument,
or set it once in your shell profile (`~/.zshrc`):

```sh
export THEO_SERVER=ubuntu@SERVER_IP
```

| To… | Run | What it does |
|---|---|---|
| **Try it first, locally** | `deploy/local.sh` | Builds the same image from your working copy (uncommitted changes included) and runs it at http://localhost:8767 with sign-in on, a copy of your library and its own accounts (`.local-prod/`). `deploy/local.sh theo user add NAME --owner` once; `logs`, `stop`. Answers need an API key in `deploy/local.env` (`ANTHROPIC_API_KEY=…`). |
| **Deploy code changes** | `deploy/update.sh` | Deploys the latest `main` on GitHub, only if CI passed on that commit: it waits while CI is still running, and refuses a commit whose CI failed or never ran (naming the failed jobs and the run's link). Then it checks that commit out on the server, rebuilds and restarts Theo, waits until it's up, and checks the library answers (`/api/library/public`). Push your commits first; it warns about anything not on GitHub. It shows the What's new lines going live, and asks first if the app changed without one. |
| **Deploy an earlier commit (roll back)** | `deploy/update.sh --to COMMIT` | The same, for an earlier commit of `main` that passed CI. A later plain `deploy/update.sh` goes back to the latest. |
| **Deploy library changes** | `deploy/push-data.sh` | After `uv run st ingest …` / `uv run st index` here: uploads the index and vectors (only what changed) and restarts Theo. |
| **Deploy book introductions** | `deploy/push-intros.sh` | After `uv run theo intros write …` here: copies the introductions to the books of the Bible from this machine's `app.db` to the server's (`theo intros export`, then `theo intros import` inside the app). Books already written on the server are kept unless `--replace`. Run it after `deploy/update.sh` has deployed the code. |
| **Read testers' feedback** | `deploy/feedback.sh` | Copies the Feedback-button messages and study mode's improvement notes from the server into `improvements/server/` (not in git) and shows what's new since last time. |
| **See which books answers recommend** | `deploy/feedback.sh` (above) | Also fetches the book queue, made nightly on the server by `theo book-queue` from everyone's answers (titles, topics and counts only): books to consider adding, most often suggested first. Decide in dev mode and record decisions in `data/book-decisions.yaml`. Install the nightly job once: `scp deploy/book-queue.cron $THEO_SERVER:/tmp/ && ssh $THEO_SERVER 'sudo install -m 644 /tmp/book-queue.cron /etc/cron.d/theo-book-queue'`. |
| **Keep sign-in to the US** | `deploy/theo.sh countries` | Downloads which country each address is in (DB-IP's free database) to the data volume; Theo then refuses sign-ins, sign-ups and invitations from outside the US, without saying why. No restart is needed. Until it has run once nothing is refused, and **Admin › People** says so. Install the monthly update once: `scp deploy/countries.cron $THEO_SERVER:/tmp/ && ssh $THEO_SERVER 'sudo install -m 644 /tmp/countries.cron /etc/cron.d/theo-countries'`. To stop checking, remove that and `data/dbip-country-lite.csv.gz`. |
| **Watch the log** | `deploy/logs.sh` | Follows Theo's log live; Ctrl-C stops watching, Theo keeps running. Each line about an answer names its chat and Claude Code session (the transcript is `data/claude/projects/-app-study/SESSION.jsonl`); `THEO_LOG_LEVEL=DEBUG` in `theo.env` adds every API call. Docker keeps 5 × 20 MB of it. Answers that failed or weren't saved are also listed on the admin page. |
| **See what it costs** | `deploy/theo.sh costs --days 30` | API cost by person, purpose, model and day (also **Admin › Usage and costs** in the sidebar). The bill itself is on the Anthropic Console's Usage and Cost pages for Theo's workspace. |
| **Manage accounts** | **Admin** in the sidebar | Approve people who signed up, set daily limits, disable accounts, give new passwords, and set the sign-up question. |
| | `deploy/theo.sh user list` | Or any `theo` command, run inside the server's app: `user approve NAME`, `user add NAME --name "Full Name"`, `user password NAME`, `user disable NAME` (`--enable` to undo), `invite --note "Ben"`, `signup` (asks for the sign-up answer; `--close` closes sign-up), `usage`. |

A change that adds a book touches both: deploy the code, then push the library.

Deploying restarts Theo: an answer being written at that moment is cut off (the reader asks
again), and everything else (accounts, conversations, the cache) is kept on the data volume.

## Other tasks (on the server)

Log in with `ssh $THEO_SERVER`, then `sudo -i` and `cd /opt/theo/deploy`.

- **Start or stop everything:** `docker compose up -d` / `docker compose down`
- **Change a setting or the API key:** edit `theo.env`, then `docker compose up -d --force-recreate theo`
- **Feedback** from friends: `data/feedback.md`
- **What to back up:** `data/` except `theology.db` and `vectors/` (which you can push again):
  `app.db` (accounts), `conversations/`, `claude/` (to continue conversations), `usage.db`,
  `feedback.md`; `llm_cache.db` is only a cache. The nightly backup below copies these.

## Other sites on the same server

Caddy can serve other websites beside Theo. Each has its own folder on the server, outside this
repository: `/opt/sites/NAME/`, with its Caddy settings in `site.caddy` and its pages in `html/`.
Caddy sees that folder as `/srv/sites/NAME/`, so that is the path to write in `site.caddy`:

```
www.example.com {
	encode gzip
	root * /srv/sites/NAME/html
	file_server
}
```

- **After adding or changing a `site.caddy`**, in `/opt/theo/deploy`:
  `docker compose exec caddy caddy reload --config /etc/caddy/Caddyfile`. No site goes down; if there
  is a mistake, Caddy says so and keeps its current settings. Fix it then: Caddy can't start with a
  broken `site.caddy`, so a later restart would take every site down, Theo included.
  Changed pages need nothing.
- **After deploying a change to `deploy/Caddyfile` or `deploy/compose.yaml`**:
  `docker compose up -d --force-recreate caddy` (a few seconds' interruption). `deploy/update.sh`
  restarts only Theo, and a reload would still read the old `Caddyfile`.
- The nightly backup below doesn't cover `/opt/sites`: keep each site's files in its own project.

## Backups

Every night at 04:15 UTC `deploy/backup.sh` copies what exists only on the server (the list
above) to a private bucket (Lightsail object storage, `theo-store-66` in us-east-1), as
`backups/theo-YYYY-MM-DD.tar.zst.age`, and keeps 30 days. Each copy is encrypted to the public key
in `deploy/backup-recipient.txt`: the server can make backups but can't read them. The private key
is in LastPass ("Theo backup key") and `~/.config/theo/backup-key.txt` on the owner's machine;
without it no backup can be opened, so keep both.

Setting it up (once):
1. Create the bucket (Lightsail › Storage › Create bucket, private) and an access key on its
   Permissions tab; save the key in LastPass.
2. `deploy/backup-key.sh`: asks for the bucket, region and key, puts them on the server
   (`/etc/theo-backup/aws.env`, root-only) and checks they work.
3. On the server: `sudo apt-get install -y age`, then install the nightly job:
   `scp deploy/backup.cron $THEO_SERVER:/tmp/ && ssh $THEO_SERVER 'sudo install -m 644 /tmp/backup.cron /etc/cron.d/theo-backup'`.
4. Run it once: `ssh $THEO_SERVER sudo /opt/theo/deploy/backup.sh`. Its log is `data/backup.log`.

Restoring (to see what a backup holds, or to rebuild the server's data):
```sh
aws s3 cp s3://theo-store-66/backups/theo-2026-12-06.tar.zst.age .     # or download it in Lightsail
age -d -i ~/.config/theo/backup-key.txt theo-2026-12-06.tar.zst.age | zstd -d | tar -xf -
```
That gives a `data/` folder; to restore the server, stop Theo, copy its files over
`/opt/theo/deploy/data/` and start it again.

## Who sees what

Friends see every work whose licence allows it (`serve_to_others` in `catalog.yaml`); the owner's
own copies of copyrighted works stay with the owner, and the 1647 Westminster text stands in for
the PCA's. Friends get plain-language answers without technical details, and
the admin page's **Questions a day** (default 10).
