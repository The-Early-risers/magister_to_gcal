FROM python:3.12-slim

# Install cron and system dependencies for Playwright Chromium
RUN apt-get update && apt-get install -y --no-install-recommends \
    cron \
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

# Add the cron job (runs at 06:00 daily)
RUN echo "0 6 * * * root /usr/local/bin/python /app/main.py >> /var/log/cron.log 2>&1" \
    > /etc/cron.d/magister-sync \
    && chmod 0644 /etc/cron.d/magister-sync

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

CMD ["/entrypoint.sh"]
