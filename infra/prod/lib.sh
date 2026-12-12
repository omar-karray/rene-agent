#!/usr/bin/env bash
# Shared by infra/prod/{deploy,backup,restore}.sh: the server's layout and small helpers. Sourced, never run.
#
#   /srv/rene/                    RENE_ROOT (owner deployer, 750)
#     shared/                     RENE_SHARED: what outlives a release
#       .env                      the stack's environment, secrets included (600)
#       authelia/                 beta.1's users file and secrets: read once by deploy.sh's import (ADR-122), kept
#                                 for a rollback to beta.1; removed by the owner in the release after the seal
#       seed/review, seed/generated, evals/assistant/sets   written from the console (the golden sets
#                                 among the sets: copied from each release by deploy.sh, read-only in the console)
#       backups/{daily,weekly,pre-deploy,golden}/<label>/   backup.sh
#       deploys.log               one line per deploy and rollback: when, who, which tag
#     releases/<sha>/             the repo at that commit (git archive), its .env a link to shared/.env
#     current -> releases/<sha>   what runs; previous -> the release before it (rollback)
# shellcheck shell=bash
# shellcheck disable=SC2034 # the variables below are read by the scripts that source this file

RENE_ROOT=${RENE_ROOT:-/srv/rene}
RENE_SHARED=${RENE_SHARED:-$RENE_ROOT/shared}
RENE_PROJECT=po-copilot # `name:` in docker-compose.yml: the volumes are po-copilot_<name>
OPS_URL=http://127.0.0.1:8081 # Traefik's loopback `ops` entry point (compose.prod.yml)
# the services that write the data a restore replaces (stopped while it is replaced)
WRITERS=(copilot-web copilot-api plane-api plane-worker plane-beat mailpit silo)
# the volumes a backup archives (beside both databases): silo holds our bucket and Plane's `uploads`. The sign-in's
# accounts, sessions and attempts are tables of René's database (ADR-122): in copilot.dump already.
VOLUMES=(mailpitdata silodata copilot-storage)
# stopped while their volume is copied (a server with files open: Mailpit's SQLite, silo's objects), seconds
STOP_FOR_COPY=(mailpit silo)

log() { printf '%s  %s\n' "$(date -u +%H:%M:%S)" "$*" >&2; }
die() {
  log "ERROR: $*"
  exit 1
}

# docker compose on a release folder (default: current); its .env brings COMPOSE_FILE and every value. Run from
# inside the folder: Compose reads COMPOSE_FILE's relative paths from the working directory, not the project's.
dc_in() {
  local dir=$1
  shift
  (cd "$dir" && docker compose --project-directory "$dir" "$@")
}
dc() { dc_in "$RENE_ROOT/current" "$@"; }

# one key of the shared .env (never printed by the callers when it is a secret)
env_get() {
  local key=$1
  grep -m1 "^${key}=" "$RENE_SHARED/.env" 2>/dev/null | cut -d= -f2- || true
}

# set one key of the shared .env in place (the file keeps its mode and owner)
env_set() {
  local key=$1 value=$2 file=$RENE_SHARED/.env
  if grep -q "^${key}=" "$file"; then
    sed -i "s|^${key}=.*|${key}=${value}|" "$file"
  else
    printf '%s=%s\n' "$key" "$value" >>"$file"
  fi
}

# a .env with one key twice is ambiguous (which one wins depends on the reader): refused
env_check_duplicates() {
  local dups
  dups=$(grep -E '^[A-Za-z0-9_]+=' "$RENE_SHARED/.env" | cut -d= -f1 | sort | uniq -d | tr '\n' ' ')
  [[ -z "$dups" ]] || die "duplicate keys in $RENE_SHARED/.env: $dups(keep one of each)"
}

# the services that keep running (restart policy other than "no"): what `up --wait` waits for
long_running() {
  dc_in "${1:-$RENE_ROOT/current}" config --format json | python3 -c '
import json, sys
services = json.load(sys.stdin)["services"]
print(" ".join(sorted(n for n, s in services.items() if s.get("restart", "no") != "no")))'
}

# The off-server copy, rclone without a config file: `offsite:` is an encrypting remote (crypt: file contents and
# names) over the backup bucket on R2, used ONLY as a backup target. Returns 1 when it is not set up (then the
# backups stay on this disk only, and say so).
offsite_env() {
  local endpoint bucket key secret pass
  endpoint=$(env_get BACKUP_R2_ENDPOINT)
  bucket=$(env_get BACKUP_R2_BUCKET)
  key=$(env_get BACKUP_R2_ACCESS_KEY_ID)
  secret=$(env_get BACKUP_R2_SECRET_ACCESS_KEY)
  pass=$(env_get BACKUP_CRYPT_PASSWORD)
  [[ -n "$endpoint" && -n "$bucket" && -n "$key" && -n "$secret" && -n "$pass" ]] || return 1
  command -v rclone >/dev/null || return 1
  export RCLONE_CONFIG_R2_TYPE=s3 RCLONE_CONFIG_R2_PROVIDER=Cloudflare RCLONE_CONFIG_R2_REGION=auto
  export RCLONE_CONFIG_R2_ENDPOINT=$endpoint RCLONE_CONFIG_R2_ACCESS_KEY_ID=$key
  export RCLONE_CONFIG_R2_SECRET_ACCESS_KEY=$secret RCLONE_CONFIG_R2_NO_CHECK_BUCKET=true
  export RCLONE_CONFIG_OFFSITE_TYPE=crypt RCLONE_CONFIG_OFFSITE_REMOTE="r2:$bucket"
  RCLONE_CONFIG_OFFSITE_PASSWORD=$(rclone obscure - <<<"$pass") # rclone wants it obscured; never on argv
  export RCLONE_CONFIG_OFFSITE_PASSWORD
}

# GET through the ops entry point with a local Host (the `*.localhost` routers), retried for a while
ops_get() {
  local host=$1 path=$2 tries=${3:-30}
  local i
  for ((i = 0; i < tries; i++)); do
    curl -fsS -o /dev/null -H "Host: $host" "$OPS_URL$path" && return 0
    sleep 2
  done
  return 1
}
