# Deploying Theo

One small Linux server runs two containers: Theo (the app and its study agent) and Caddy, which
serves it over HTTPS with a free Let's Encrypt certificate. The library index is published from a
development machine to a bucket, and the server pulls it from there (The library's bucket, below);
accounts, conversations and caches live in `deploy/data/` on the server.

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

3. **The library.** On your own machine, from the repository (the bucket and its keys: The
   library's bucket, below):

   ```sh
   deploy/library-key.sh ubuntu@SERVER_IP     # the read-only key; builds Theo's image, a few minutes
   deploy/pull-data.sh ubuntu@SERVER_IP       # the live release: about 0.9 GB to download
   ```

   Without a bucket, `deploy/push-data.sh --direct ubuntu@SERVER_IP` copies the library straight
   from this machine instead.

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
| **Deploy library changes** | `deploy/push-data.sh` | After `uv run st ingest …` / `uv run st index` here, once you like the result: publishes the library as a release in the bucket (the index, its vectors, and the texts and books it was built from; only files the bucket lacks are uploaded), then the server pulls it, as below. Refused if someone else has published since this library was built: pull theirs first (`deploy/pull-data.sh --here`). |
| **Publish without touching the server** | `deploy/push-data.sh --s3-only` | The release becomes the live one in the bucket; the server keeps its library until `deploy/pull-data.sh`. |
| **Have the server take the live release** | `deploy/pull-data.sh` | The server downloads the index and vectors beside its live copy, checks them against the release's checksums, swaps them in, restarts Theo and checks the library answers. A failed or corrupt download changes nothing. Nothing to download: Theo is left running. |
| **Unlock an account** | `deploy/theo.sh user disable NAME --enable` | An account is locked at once for a message that tries to exploit Theo (`src/theo/gatekeeper.py`). Admin › People shows the message and can enable it again; this does the same, and is the way back in if the owner's own account is locked. |
| **Update the gates' wording** | `deploy/push-gates.sh` | Copies the private wording of the checks on questions (`gates.yaml` in the private repository `theology-private`, cloned beside this one) to the server's data folder and restarts Theo. Run it before the first deploy that has the gates, and after changing the wording. Without it Theo uses plain stand-ins, and Admin › Settings says so. |
| **Prepare the topics** | `deploy/theo.sh prepare-topics` | Works out every `st topic` ahead of time, so no reader waits for one. `update.sh` and `pull-data.sh` start it in the background by themselves (over an hour the first time and about $1.50 of Jev; later only what changed), so run it by hand only to watch it or after it stopped early. |
| **Roll the library back** | `deploy/pull-data.sh --to RELEASE` | The same, for an earlier release (the last five are kept). `uv run python -m st.release status` lists them, and each pull names the release it replaced. A later plain `deploy/pull-data.sh` returns to the live one. |
| **Undo a bad publish for everyone** | `uv run python -m st.release live RELEASE` | Makes an earlier release the live one again in the bucket, so a plain `deploy/pull-data.sh` and every other machine get it. `--to` alone fixes only the server. A machine built on the release this replaces must pull before it can publish. |
| **Bring this machine up to date** | `deploy/pull-data.sh --here` | For a development machine: a new one, or after someone else published. Fetches the live release's index, vectors, texts and books. An index you built here and haven't published is left alone (`--replace` overwrites it); the texts and books are merged with yours, and it tells you to run `uv run st index` before publishing. |
| **Rehearse a pull** | `deploy/pull-data.sh --local` | The copy `deploy/local.sh` runs pulls, in the same image and by the same steps as the server. |
| **Deploy book introductions** | `deploy/push-intros.sh` | After `uv run theo intros write …` here: copies the introductions to the books of the Bible from this machine's `app.db` to the server's (`theo intros export`, then `theo intros import` inside the app). Books already written on the server are kept unless `--replace`. Run it after `deploy/update.sh` has deployed the code. |
| **Read testers' feedback** | `deploy/feedback.sh` | Copies the Feedback-button messages and study mode's improvement notes from the server into `improvements/server/` (not in git) and shows what's new since last time. |
| **See which books answers recommend** | `deploy/feedback.sh` (above) | Also fetches the book queue, made nightly on the server by `theo book-queue` from everyone's answers (titles, topics and counts only): books to consider adding, most often suggested first. Decide in dev mode and record decisions in `data/book-decisions.yaml`. Install the nightly job once: `scp deploy/book-queue.cron $THEO_SERVER:/tmp/ && ssh $THEO_SERVER 'sudo install -m 644 /tmp/book-queue.cron /etc/cron.d/theo-book-queue'`. |
| **Keep sign-in to the US** | `deploy/theo.sh countries` | Downloads which country each address is in (DB-IP's free database) to the data volume; Theo then refuses sign-ins, sign-ups and invitations from outside the US, without saying why (except people you allow: **Allow abroad** beside their name, or **Allow from outside the US** when inviting them). No restart is needed. Until it has run once nothing is refused, and **Admin › People** says so. Install the monthly update once: `scp deploy/countries.cron $THEO_SERVER:/tmp/ && ssh $THEO_SERVER 'sudo install -m 644 /tmp/countries.cron /etc/cron.d/theo-countries'`. To stop checking, remove that and `data/dbip-country-lite.csv.gz`. |
| **Watch the log** | `deploy/logs.sh` | Follows Theo's log live; Ctrl-C stops watching, Theo keeps running. Each line about an answer names its chat and Claude Code session (the transcript is `data/claude/projects/-app-study/SESSION.jsonl`); `THEO_LOG_LEVEL=DEBUG` in `theo.env` adds every API call. Docker keeps 5 × 20 MB of it. Answers that failed or weren't saved are also listed on the admin page. |
| **See what it costs** | `deploy/theo.sh costs --days 30` | API cost by person, purpose, model and day (also **Admin › Usage and costs** in the sidebar). The bill itself is on the Anthropic Console's Usage and Cost pages for Theo's workspace. |
| **Manage accounts** | **Admin** in the sidebar | Approve people who signed up, set daily limits, disable accounts, give new passwords, and set the sign-up question. |
| | `deploy/theo.sh user list` | Or any `theo` command, run inside the server's app: `user approve NAME`, `user add NAME --name "Full Name"`, `user password NAME`, `user disable NAME` (`--enable` to undo), `invite --note "Ben"`, `signup` (asks for the sign-up answer; `--close` closes sign-up), `usage`. |

A change that adds a book touches both: deploy the code, then push the library.

Set the bucket beside `THEO_SERVER` in your shell profile, on every machine that publishes or pulls:

```sh
export ST_LIBRARY_STORE=s3://BUCKET
```

Deploying restarts Theo: an answer being written at that moment is cut off (the reader asks
again), and everything else (accounts, conversations, the cache) is kept on the data volume.

## Other tasks (on the server)

Log in with `ssh $THEO_SERVER`, then `sudo -i` and `cd /opt/theo/deploy`.

- **Start or stop everything:** `docker compose up -d` / `docker compose down`
- **Change a setting or the API key:** edit `theo.env`, then `docker compose up -d --force-recreate theo`
- **Feedback** from friends: `data/feedback.md`
- **What to back up:** `data/` except `theology.db` and `vectors/` (which you can pull again):
  `app.db` (accounts), `conversations/`, `claude/` (to continue conversations), `usage.db`,
  `journal.db` (readers' private journals: never copy it to a development machine), `feedback.md`; `llm_cache.db` is only a cache. The nightly backup below copies these.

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
above) to a private bucket (Lightsail object storage, its name is in the server's `/etc/theo-backup/aws.env`), as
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
aws s3 cp s3://BUCKET/backups/theo-2026-12-06.tar.zst.age .     # or download it in Lightsail
age -d -i ~/.config/theo/backup-key.txt theo-2026-12-06.tar.zst.age | zstd -d | tar -xf -
```
That gives a `data/` folder; to restore the server, stop Theo, copy its files over
`/opt/theo/deploy/data/` and start it again.

## The library's bucket

The published library has one home, a private S3 bucket, so that any development machine can
publish to it and the server (or a new machine) can pull from it. It is a standard S3 bucket in
the same AWS account and region as the server: not a Lightsail bucket, and not the backups' bucket.
The code is `src/st/release/`.

What is in it:

- `blobs/<sha256>`: every file, stored once under the hash of its content: the index
  (`theology.db`, compressed with zstd: about 550 MB for 2.3 GB), the vectors, and the working set
  (`texts/` and `data/books/`). A file two releases share is uploaded once.
- `releases/<id>/manifest.json`: one release: which files it has, by path and hash; the index
  build and git commit it came from; who published it, when, and on which release it was built.
  Releases are never changed. An ID is its time: `20261214T180253Z-428016`.
- `current.json`: the pointer: which release is live, and the ones before it.

How publishing stays safe with several machines:

- A machine remembers which release its library came from (`data/library-release.json`, not in
  git). Publishing is refused when the live release is a different one, because the new index would
  lack whatever that release added: pull it, run `uv run st index`, and publish again. `--force`
  publishes anyway.
- The pointer is moved last, by a conditional write (S3's `If-Match`): it succeeds only if the
  pointer is still what this machine read before uploading. Of two machines publishing at once, one
  wins; the other's upload is not made live, and it is told to pull and rebuild. Indexes are never merged.
- A release takes its texts and books from the machine that publishes it, and a pull removes the
  files a release dropped. So a machine that has only the index (the server), or that lacks more
  than a tenth of the texts and books of the release it was built on, is refused.
- Pulling merges the texts and books file by file: a file only the release changed is taken, one
  only you changed is kept, and one changed on both sides is kept as yours and listed.
- The five most recent live releases are kept (`--keep`). Older ones are pruned at the next
  publish, with every file no kept release lists. Nothing younger than two days is pruned: it may
  be a publish still under way.

Setting it up (once). These create AWS resources; read them before running them:

1. **The bucket**, in the server's region (the Lightsail console shows it beside the instance's name):

   ```sh
   BUCKET=theo-library-SOMETHING            # the name must be unique in all of AWS
   REGION=us-east-1
   aws s3api create-bucket --bucket $BUCKET --region $REGION \
     $([ $REGION = us-east-1 ] || echo "--create-bucket-configuration LocationConstraint=$REGION")
   aws s3api put-public-access-block --bucket $BUCKET --public-access-block-configuration \
     BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
   aws s3api put-bucket-versioning --bucket $BUCKET --versioning-configuration Status=Enabled
   aws s3api put-bucket-lifecycle-configuration --bucket $BUCKET \
     --lifecycle-configuration file://deploy/library-lifecycle.json
   ```

   The last two are a safety net: a file deleted by mistake (or by a bad prune) can be brought back
   for 30 days, and uploads that were cut off are cleaned up after 7.
2. **The server's read-only key.** A user that can list and read this bucket and nothing else
   (`deploy/library-policy-read.json`); a Lightsail instance can't be given a role, so it gets a key:

   ```sh
   sed "s/BUCKET/$BUCKET/" deploy/library-policy-read.json > /tmp/library-read.json
   aws iam create-user --user-name theo-library-reader
   aws iam put-user-policy --user-name theo-library-reader --policy-name theo-library-read \
     --policy-document file:///tmp/library-read.json
   aws iam create-access-key --user-name theo-library-reader    # shows the secret once: save it in LastPass
   deploy/library-key.sh                                        # puts it on the server and checks it
   ```

   `deploy/library-key.sh` needs the server's Theo to have this code, so run `deploy/update.sh` first.
3. **A publisher's access**, one per person or machine, so that one can be cut off without the
   others (`deploy/library-policy-publish.json`: read, write and delete in this bucket only). For a
   person, a user and a key (`aws configure --profile theo-library`, then `AWS_PROFILE=theo-library`
   when running the scripts, unless it is your default profile):

   ```sh
   sed "s/BUCKET/$BUCKET/" deploy/library-policy-publish.json > /tmp/library-publish.json
   aws iam create-user --user-name theo-library-publisher-NAME
   aws iam put-user-policy --user-name theo-library-publisher-NAME --policy-name theo-library-publish \
     --policy-document file:///tmp/library-publish.json
   aws iam create-access-key --user-name theo-library-publisher-NAME
   ```

   An EC2 development server needs no key: attach the same policy to its instance role.
4. `export ST_LIBRARY_STORE=s3://$BUCKET` in the shell profile, then the first release:
   `uv run python -m st.release status` (should say "Live release: none yet"),
   `deploy/push-data.sh --s3-only` (about 2.3 GB the first time, with every text and book; later
   ones send the index and whatever else changed), and `deploy/pull-data.sh`.

Trying it out without AWS or the server: `ST_LIBRARY_STORE` may be a folder, which then stands in
for the bucket (`ST_LIBRARY_STORE=/tmp/library-bucket deploy/push-data.sh --s3-only`; note that
this records that folder's release as the one your library was built on, so delete
`data/library-release.json` afterwards). `deploy/pull-data.sh --local` then pulls it into the copy
`deploy/local.sh` runs, by the server's steps. A prefix in the real bucket works the same way
(`s3://BUCKET/scratch`).

Taking something out of the bucket for good (a file that should never have been published) is
deliberately slow by the ordinary route: a file goes only when none of the five kept releases lists
it, then after the two days' grace, and then stays 30 more days as an old version. To remove it at
once, as the account's owner (the publishers' policy can't delete versions):

1. Remove the file here, rebuild (`uv run st index`) and publish, so the live release is clean.
2. Find its key: `shasum -a 256 FILE` gives the hash, and the key is `blobs/HASH` (the index is
   `blobs/HASH.zst`, the hash being that of `theology.db` itself).
3. Delete every release that lists it: `aws s3 rm s3://$BUCKET/releases/ID/manifest.json` for each
   (`grep -l HASH` over the manifests, or simply every release but the live one).
4. Delete every version of the file:
   `aws s3api list-object-versions --bucket $BUCKET --prefix blobs/HASH`, then
   `aws s3api delete-object --bucket $BUCKET --key blobs/HASH --version-id ID` for each version and
   delete marker it lists.

A text that was in the index is also inside every `theology.db` built with it, so those releases'
indexes (step 3 names them) need the same treatment.

If a pull leaves the server without a working library: `deploy/pull-data.sh --to RELEASE` for the
release it had before (the failed pull names it), or `deploy/push-data.sh --direct`, which copies
this machine's index and vectors straight to the server as before the bucket existed. Keep
`--direct` until the bucket has been used for real a few times.

## Who sees what

Friends see every work whose licence allows it (`serve_to_others` in `catalog.yaml`); the owner's
own copies of copyrighted works stay with the owner, and the 1647 Westminster text stands in for
the PCA's. Friends get plain-language answers without technical details, and
the admin page's **Questions a day** (default 10).
