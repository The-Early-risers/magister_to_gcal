# ADR-002: Run cron inside the container rather than using an external scheduler

Date proposed: 2026-03-11
Date accepted:2026-03-12
Status: Accepted

## Context

The sync tool must run automatically at 6am every day. The Docker container
runs on a Proxmox VM. Several scheduling options exist: cron inside the
container, Proxmox's built-in task scheduler, `docker run` triggered by a host
cron job, or a systemd timer on the host.

## Decision

Run a standard `cron` daemon inside the container as the container process
(`CMD ["cron", "-f"]`). The cron job is baked into the Docker image as
`/etc/cron.d/magister-sync`. The container uses `restart: unless-stopped` to
ensure it recovers from crashes automatically.

## Alternatives considered

- **Host cron + `docker run`** — rejected: requires a cron entry on the
  Proxmox host, coupling the schedule to the host OS. If the container is
  renamed or moved, the host cron must be updated manually. The container would
  also stop after each run rather than staying up, making logs harder to
  inspect.

- **Proxmox task scheduler** — rejected: Proxmox's built-in scheduler is
  designed for VM-level operations, not application workloads. Scheduling a
  Docker container invocation this way is non-standard and adds Proxmox-specific
  operational knowledge to the runbook.

- **systemd timer on the host** — rejected: ties the schedule to a specific
  host OS and systemd configuration. Increases operational surface area; the
  container should be self-contained.

- **Python `schedule` library inside the container** — rejected: adds a Python
  dependency for a problem already solved by the OS. Cron is a universal,
  well-understood scheduling primitive.

## Consequences

**Easier:**
- The container is fully self-contained — deploy once, runs forever
- Schedule is version-controlled as part of the image
- `docker compose up -d` is the only deployment command needed

**Harder / constrained:**
- Environment variables must be explicitly exported to `/etc/environment` before
  cron starts, because cron does not inherit the Docker environment. This is
  handled in `entrypoint.sh`.
- Container logs are split: `docker logs` shows the entrypoint; sync output
  goes to `/var/log/cron.log` inside the container.

## References

- `Dockerfile` — cron installation and job definition
- `docker-compose.yml` — restart policy and env_file
- `entrypoint.sh` — exports environment for cron before starting daemon
