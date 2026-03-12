# First-Run Setup

This guide covers everything needed to get the container running for the first
time. Steps 1–5 are one-time manual steps. After that, the container runs
unattended.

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
| `TIMEZONE` | IANA timezone string, e.g. `Europe/Amsterdam` |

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
Ensuring calendar 'My Calendar' exists...
Fetching events from Magister (YYYY-MM-DD to YYYY-MM-DD)...
Fetched N events.
Synchronizing with Google Calendar...
Sync complete
```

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

Delete `token.json` from the volume, run the OAuth flow locally (Step 4
again), transfer the new file (Step 5), and re-copy it to the volume (Step 6).

### Storage state invalid

Delete `storage_state.json` from the volume. The next sync will log in
automatically using the credentials in `.env`.

```bash
VOLUME_PATH=$(docker volume inspect magister_data --format '{{ .Mountpoint }}')
sudo rm "$VOLUME_PATH/storage_state.json"
```

---

## Scheduled run time

The container runs the sync at **6:00am** daily. The schedule is defined in
`/etc/cron.d/magister-sync` inside the image. To change the time, update the
`Dockerfile` and rebuild the image.

Sync output is logged to `/var/log/cron.log` inside the container:

```bash
docker exec magister_sync tail -f /var/log/cron.log
```
