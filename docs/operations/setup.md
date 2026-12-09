# First-Run Setup

This guide covers everything needed to get the container running for the first
time. Steps 1–5 are one-time manual steps. After that, the container runs
unattended.

**Google access: use a service account (recommended, ADR-004).** It needs no browser
step and its access never expires. Follow "Google access with a service account" below
instead of steps 3–5. Steps 3–5 (OAuth) remain for local use.

Already running the container? See "Upgrading an existing deployment" at the end.

**Two machines are involved:**
- **Local machine** (your Mac) — used for the one-time Google OAuth step, which requires a browser
- **Proxmox host** — where the Docker container runs permanently

Steps that run on the Proxmox host are marked 🖥️. Steps that run on your local
Mac are marked 💻. Steps 1 and 2 run on both.

---

## Prerequisites

- Docker and Docker Compose installed on the Proxmox host
- Git installed on the Proxmox host
- A Google Cloud project with the Calendar API enabled and a Desktop OAuth
  client ID (see step 3)
- Python 3.12 available on your local Mac for the one-time Google OAuth step

---

## Step 1 — Clone the repository 🖥️

On the Proxmox host, clone the repo and enter the project directory:

```bash
git clone https://github.com/The-Early-risers/magister_to_gcal.git
cd magister_to_gcal
```

All subsequent commands on the Proxmox host run from this directory.

---

## Step 2 — Create the `.env` file 🖥️

Copy the example and fill in real values:

```bash
cp .env.example .env
```

Edit `.env` and set:

| Variable | Description |
|---|---|
| `MAGISTER_BASE_URL` | Your school's Magister URL, e.g. `https://zaam.magister.net` |
| `MAGISTER_PERSON_ID` | Your child's Magister person ID (integer) |
| `MAGISTER_SCHOOL` | School name as it appears in the Magister login autocomplete |
| `MAGISTER_USERNAME` | Magister username |
| `MAGISTER_PASSWORD` | Magister password |
| `GCALENDAR_NAME` | Name for the Google Calendar to create/use |
| `TIMEZONE` | IANA timezone string, e.g. `Europe/Amsterdam`. Also the container's clock: the sync runs at 06:00 in this zone |
| `GCALENDAR_ID` | Service-account mode: the calendar's id (Google Calendar → the calendar's settings → "Integrate calendar" → Calendar ID) |
| `SERVICE_ACCOUNT_KEY_FILE` | Service-account mode: path to the JSON key, e.g. `/data/service-account.sa.json` |
| `REPORT_URL` | Optional: Home Assistant webhook URL the run report is POSTed to (see "Run reports and alerts") |

`MAGISTER_PERSON_ID` has no default: the tool refuses to start without it. Set both
`GCALENDAR_ID` and `SERVICE_ACCOUNT_KEY_FILE`, or neither (OAuth); one alone is refused.

The `.env` file is listed in `.gitignore` and must never be committed.

---

## Step 3 — Google OAuth credentials 💻

Do this on your local Mac.

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project (or use an existing one)
3. Enable the **Google Calendar API**
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**
5. Choose **Desktop app**
6. Download the JSON file and save it as `credentials.json` in this project root

`credentials.json` is in `.gitignore` and must never be committed.

---

## Step 4 — Complete the one-time Google OAuth flow 💻

Do this on your local Mac — it requires a browser to open.

First, clone the repo locally and copy in your `.env` and `credentials.json`:

```bash
git clone https://github.com/The-Early-risers/magister_to_gcal.git
cd magister_to_gcal
# copy your .env and credentials.json into this directory
```

Then run the OAuth flow:

```bash
# Install dependencies
pip install -r requirements.txt

# Complete OAuth flow — a browser will open
python main.py
```

The tool will:
1. Open a browser for Google OAuth — grant calendar access
2. Attempt to connect to Magister (may fail at this point — that is fine)

The important output is `token.json` in the current directory. Once it exists,
the OAuth step is complete.

---

## Step 5 — Transfer credentials to the Proxmox host 💻 → 🖥️

Copy `credentials.json` and `token.json` from your local Mac to the Proxmox
host. Replace `proxmox-host` with the hostname or IP of your Proxmox server
and `user` with your SSH username:

```bash
# Run on your local Mac, from the project directory
scp credentials.json token.json user@proxmox-host:~/magister_to_gcal/
```

---

## Step 6 — Create the Docker volume and load credentials 🖥️

Back on the Proxmox host:

```bash
# Create the named volume (once only)
docker volume create magister_data

# Find where Docker stores the volume
VOLUME_PATH=$(docker volume inspect magister_data --format '{{ .Mountpoint }}')

# Copy credentials and token into the volume
sudo cp credentials.json "$VOLUME_PATH/"
sudo cp token.json "$VOLUME_PATH/"
```

`credentials.json` is needed for token refresh. `token.json` contains your
refresh token — keep both files protected with appropriate filesystem
permissions.

---

## Step 7 — Start the container 🖥️

```bash
docker compose up -d --build
```

The container builds, exports the environment to cron, and waits for 6am.

To verify the setup immediately, trigger a manual sync:

```bash
docker exec magister_sync python /app/main.py
```

Check the output for errors. A successful first run looks like:

```
Fetching events from Magister (YYYY-MM-DD to YYYY-MM-DD)...
Fetched N items (0 skipped).
Sync complete: SyncResult(fetched=N, created=..., updated=..., deleted=..., skipped=0)
```

The exit code is 0, and `/data/run_report.json` says `"status": "ok"`.

---

## Step 8 — Verify persistence 🖥️

Restart the container and confirm the sync still works:

```bash
docker compose restart
docker exec magister_sync python /app/main.py
```

---

## Troubleshooting

### Magister login fails

The automatic login uses the three-field form on the Magister login page. If
the selectors have changed (Magister updates their login UI occasionally),
update the selectors in `magister_to_gcal/agenda_sources/magister_browser.py`
in the `_login()` method.

### Google token expired or revoked

With a service account this cannot happen; switch to one (below). With OAuth: an OAuth
client whose consent screen is in **Testing** status gets refresh tokens that expire after
7 days. Either publish it ("In production") or move to a service account. Then delete `token.json` from the volume, run the OAuth flow locally (Step 4
again), transfer the new file (Step 5), and re-copy it to the volume (Step 6).

### A run failed with EmptyFetchError

Magister returned no lessons while `state.db` holds lessons inside the 14-day window, so
the run stopped without changing the calendar. Usually a Magister outage or a changed API;
check the next run. If the schedule really is empty (a holiday longer than two weeks), the
run fails each day until lessons return; nothing is deleted meanwhile.

### Uptime Kuma says "Magister sync" is down

The monitor's message is the run's error, or says the report is missing or older than 3
hours (today's 06:00 run did not finish or did not report). "No heartbeat" means the push
script on the host did not run in 26 hours. Check the container is running, then run once
by hand (below) and `~/bin/magister_push.py --dry-run` on the host.

### An event deleted by hand comes back

Expected: the sync recreates a lesson Magister still has. Hide it in Google Calendar
instead, or let it pass.

### Storage state invalid

Delete `storage_state.json` from the volume. The next sync will log in
automatically using the credentials in `.env`.

```bash
VOLUME_PATH=$(docker volume inspect magister_data --format '{{ .Mountpoint }}')
sudo rm "$VOLUME_PATH/storage_state.json"
```

---

## Scheduled run time

The container runs the sync at **06:00 in `TIMEZONE`** daily, following daylight
saving time. `entrypoint.sh` sets the container's clock to `TIMEZONE` at start (Debian's
cron has no per-job timezone), and the schedule is in `/etc/cron.d/magister-sync` inside
the image. To change the time, update the `Dockerfile` and rebuild the image.

Sync output is logged to `/var/log/cron.log` inside the container:

```bash
docker exec magister_sync tail -f /var/log/cron.log
```

---

## Google access with a service account 💻 🖥️

Replaces steps 3–5. Done once, in a browser on any machine.

1. In [Google Cloud Console](https://console.cloud.google.com), in a project with the
   **Google Calendar API** enabled: **IAM & Admin → Service Accounts → Create service
   account**. No roles are needed.
2. Open the account → **Keys → Add key → Create new key → JSON**. The file downloads once;
   treat it like a password.
3. In Google Calendar (the account that owns the calendar): the calendar's **Settings and
   sharing → Share with specific people** → add the service account's email
   (`…@….iam.gserviceaccount.com`) with **Make changes to events**.
4. In the same settings page, copy the **Calendar ID**.
5. On the Proxmox host, copy the key into the volume and set the two variables in `.env`:

```bash
VOLUME_PATH=$(docker volume inspect magister_data --format '{{ .Mountpoint }}')
sudo cp service-account.sa.json "$VOLUME_PATH/"
sudo chmod 600 "$VOLUME_PATH/service-account.sa.json"
# .env:
#   GCALENDAR_ID=<the calendar id>
#   SERVICE_ACCOUNT_KEY_FILE=/data/service-account.sa.json
```

Delete the downloaded key from your Mac afterwards. `token.json` and `credentials.json` are
no longer used and can be removed from the volume.

---

## Run reports and alerts 🏠

Every run writes `/data/run_report.json`:

```json
{"status": "ok", "timestamp": "2026-12-10T06:00:41+00:00", "fetched": 61, "created": 2,
 "updated": 3, "deleted": 0, "skipped": 0, "window_start": "...", "window_end": "...",
 "error": null}
```

On failure `status` is `"failed"`, `error` says why (the password and tokens are redacted),
and the process exits 1. With `REPORT_URL` set, the same JSON is POSTed there.

**Alerts go through the house's infra monitoring** (Uptime Kuma on docker-02, which alerts
the phone through Home Assistant with Telegram as a backup). Uptime Kuma monitor **#30
"Magister sync"** is a Push monitor with a 26-hour heartbeat. At 06:20 a script in
`aaron`'s crontab on docker-02, `~/bin/magister_push.py`, reads `/data/run_report.json`
with `docker exec` and pushes up (with the counts) or down (with the error, or because the
report is missing or more than 3 hours old). No push in 26 hours is also an alert, which
catches a stopped container or a broken cron.

The push is made from the host because the container's macvlan address cannot reach a
service on its own host. The script and its notes live in the Home_Automation repo,
`projects/infrastructure/monitoring/magister-check/` (monitor table in that folder's
`CLAUDE.md`). `REPORT_URL` is not used in this deployment.

---

## Cleaning up duplicate events 🖥️

Lists events in the target calendar that carry the same Magister id. It keeps the one
`state.db` maps (else the earliest created) and deletes the rest only with `--apply`:

```bash
docker exec magister_sync python -m magister_to_gcal.cleanup          # dry run: lists only
docker exec magister_sync python -m magister_to_gcal.cleanup --apply  # deletes the listed ones
```

Read the dry run first. Deleted events go to the calendar's trash in Google Calendar.

---

## Upgrading an existing deployment 🖥️

1. Before changing anything, keep the old container's log, which says why the sync stopped:
   `docker exec magister_sync tail -n 200 /var/log/cron.log > ~/magister-cron-before.log`
2. Set up the service account (above) and add `GCALENDAR_ID` and `SERVICE_ACCOUNT_KEY_FILE`
   to `.env`. Check `MAGISTER_PERSON_ID` is set: it no longer has a default.
3. `git pull` and `docker compose up -d --build`.
4. Run once by hand and check the report:
   `docker exec magister_sync python /app/main.py; echo "exit $?"` then
   `docker exec magister_sync cat /data/run_report.json`.
   The first run updates every event once (new titles and descriptions) and records each
   event's start in `state.db`.
5. Run the duplicate cleanup (dry run, then `--apply`).
6. Break it on purpose once: set a wrong `MAGISTER_PASSWORD`, run by hand, and check the Home
   Assistant notification arrives. Then put the password back.
