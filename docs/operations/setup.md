# First-Run Setup

This guide covers everything needed to get the container running for the first
time. Steps 1–4 are one-time manual steps. After that, the container runs
unattended.

---

## Prerequisites

- Docker and Docker Compose installed on the host
- A Google Cloud project with the Calendar API enabled and a Desktop OAuth
  client ID (see step 3)
- Python 3.11 or 3.12 available locally for the one-time Google OAuth step

---

## Step 1 — Create the Docker volume

The Docker volume stores all runtime state: Magister session, Google token,
sync database. Create it once before the first `docker compose up`.

```bash
docker volume create magister_data
```

---

## Step 2 — Create the `.env` file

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

## Step 3 — Google OAuth credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project (or use an existing one)
3. Enable the **Google Calendar API**
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**
5. Choose **Desktop app**
6. Download the JSON file and save it as `credentials.json` in this project root

`credentials.json` is in `.gitignore` and must never be committed.

---

## Step 4 — Complete the one-time Google OAuth flow

This step runs locally (requires a browser). It generates `token.json`, which
the container uses for all subsequent runs.

```bash
# Install dependencies locally
pip install -r requirements.txt

# Complete OAuth flow — a browser will open
python main.py
```

The tool will:
1. Open a browser for Google OAuth — grant calendar access
2. Attempt to connect to Magister (may fail if credentials aren't in `.env` yet)

If Magister fails at this point, that is fine — the important output is
`token.json` in the current directory.

---

## Step 5 — Copy state files to the Docker volume

The Docker volume is mounted at `/data` inside the container. Copy the files
you generated locally:

```bash
# Find where Docker stores the named volume
VOLUME_PATH=$(docker volume inspect magister_data --format '{{ .Mountpoint }}')

# Copy credentials and token
sudo cp credentials.json "$VOLUME_PATH/"
sudo cp token.json "$VOLUME_PATH/"
```

`credentials.json` is needed for token refresh. `token.json` contains your
refresh token — keep both files protected with appropriate filesystem
permissions.

---

## Step 6 — Start the container

```bash
docker compose up -d
```

The container starts, exports the environment to cron, and waits for 6am.

To verify the setup immediately, trigger a manual sync:

```bash
docker exec magister_sync python /app/main.py
```

Check the output for errors. If the Magister session needs to be established
for the first time, run this command and watch for:

```
Fetching events from Magister (YYYY-MM-DD to YYYY-MM-DD)...
Fetched N events.
Sync complete
```

---

## Step 7 — Verify persistence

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
again), and re-copy the file (Step 5).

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
