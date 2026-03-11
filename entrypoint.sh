#!/bin/bash
set -e

# Export all current environment variables so cron jobs can read them.
# Cron does not inherit the Docker container environment by default.
printenv | grep -v "^_" >> /etc/environment

# Start cron in the foreground (keeps the container alive).
exec cron -f
