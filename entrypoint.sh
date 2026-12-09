#!/bin/bash
# WHAT:    Container start: sets the system timezone from TIMEZONE, exports the environment for
#          cron, and runs cron in the foreground.
# WHY:     The cron entry "0 6 * * *" fires in the system timezone. The image's default is
#          UTC, so the sync ran at 07:00 Amsterdam time in winter and 08:00 in summer (brief
#          item 6). Debian's cron has no per-file CRON_TZ (that is cronie's), so the system
#          zone is set instead; it follows daylight saving time on its own.
# ASSUMES: tzdata is installed (Dockerfile). TIMEZONE is an IANA name (default Europe/Amsterdam).
# BREAKS:  The daily sync time. A wrong TIMEZONE stops the container here, loudly.
set -euo pipefail

TZ_NAME="${TIMEZONE:-Europe/Amsterdam}"
if [ ! -f "/usr/share/zoneinfo/${TZ_NAME}" ]; then
    echo "TIMEZONE=${TZ_NAME} is not a known IANA timezone" >&2
    exit 1
fi
ln -snf "/usr/share/zoneinfo/${TZ_NAME}" /etc/localtime
echo "${TZ_NAME}" > /etc/timezone

# Export all current environment variables so cron jobs can read them.
# Cron does not inherit the Docker container environment by default.
printenv | grep -v "^_" >> /etc/environment

# Start cron in the foreground (keeps the container alive).
exec cron -f
