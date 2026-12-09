# Pinned to Debian 12 (bookworm), as the server already did by hand: python:3.12-slim now
# means Debian 13, where `playwright install --with-deps` for Playwright 1.50 is not supported.
FROM python:3.12-slim-bookworm

# Install cron and tzdata (entrypoint.sh sets the system timezone from TIMEZONE, so the
# 06:00 cron entry fires at 06:00 local time).
RUN apt-get update && apt-get install -y --no-install-recommends \
    cron \
    tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first (better layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright Chromium and all required system libraries
RUN playwright install --with-deps chromium

# Copy application code
COPY . .

# Create data directory for volume mount
RUN mkdir -p /data

# Add the cron job: 06:00 daily in the system timezone, which entrypoint.sh sets to TIMEZONE.
# stdout and stderr both go to the log (a failed report POST is reported on stderr).
RUN echo "0 6 * * * root /usr/local/bin/python /app/main.py >> /var/log/cron.log 2>&1" \
    > /etc/cron.d/magister-sync \
    && chmod 0644 /etc/cron.d/magister-sync

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

CMD ["/entrypoint.sh"]
