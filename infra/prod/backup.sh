#!/usr/bin/env bash
# Back up the production stack, as `deployer` (docs/DEPLOY.md « Backups »). Restore: restore.sh.
#
#   backup.sh daily               nightly (systemd timer rene-backup.timer): both databases and the volumes (silo's
#                                 objects included); kept 7 days, Sunday's also kept 4 weeks (weekly/); copied
#                                 off the server
#   backup.sh pre-deploy <sha>    both databases only, before deploy.sh migrates; the last 5 kept (on this disk)
#   backup.sh golden [label]      the golden demo state (the server's `make demo-bake`, rule 13): all of it,
#                                 never pruned, copied off the server; `restore.sh golden [label]` is the reset
#
# What a backup folder holds (backups/<kind>/<label>/):
#   copilot.dump   pg_dump -Fc of René's database (pgvector included: the extension is in the dump)
#   plane.dump     pg_dump -Fc of Plane's database (Postgres 15)
#   <volume>.tar   silodata (our bucket and Plane's `uploads`), mailpitdata (the inbox channel), copilot-storage
#                  (the `local` backend); silo and Mailpit are stopped for their copy (seconds). The sign-in's
#                  accounts and sessions are in copilot.dump (ADR-122)
#   manifest.txt   when, the release tag, DEMO_NOW, the images; SHA256SUMS the checksums
#   offsite.txt    where the off-server copy is (offsite:<kind>/<label>), or why there is none
# Off the server: the folder, encrypted by rclone (crypt) before it leaves, into an R2 bucket used only as a backup
# target (lib.sh offsite_env; the bucket's lifecycle rule expires daily/ after 30 days, a lock rule protects it
# 7 days). A failed off-server copy keeps the local backup and exits 1 (systemd shows the unit failed).
# Not backed up, on purpose: Plane's valkey (a cache) and rabbitmq (a queue: purged on restore), Traefik's
# certificates (re-issued), the embedding model files (a cache).
set -Eeuo pipefail
# shellcheck source=infra/prod/lib.sh
source "$(dirname "$(readlink -f "$0")")/lib.sh"

KEEP_DAILY_DAYS=7
KEEP_WEEKLY_DAYS=28
KEEP_PRE_DEPLOY=5

dump_databases() {
  local dest=$1
  log "pg_dump copilot"
  # shellcheck disable=SC2016 # expanded by the container's shell (the image's own variables)
  dc exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' >"$dest/copilot.dump"
  log "pg_dump plane"
  # shellcheck disable=SC2016
  dc exec -T plane-db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' >"$dest/plane.dump"
}

# a volume through a throwaway container: the stack's own Postgres image (already on the server), no network
archive_volume() {
  local volume=$1 dest=$2 image
  image=$(dc config --format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["postgres"]["image"])')
  docker run --rm --pull never --network none -v "${RENE_PROJECT}_${volume}:/v:ro" "$image" \
    tar -C /v -cf - . >"$dest/$volume.tar"
}

archive_volumes() {
  local dest=$1 volume service stop
  for volume in "${VOLUMES[@]}"; do
    log "archive $volume"
    stop=""
    for service in "${STOP_FOR_COPY[@]}"; do
      [[ "$volume" == "${service}data" ]] && stop=$service
    done
    if [[ -n "$stop" ]]; then
      # files held open by a server (Mailpit's SQLite, silo's objects): stopped for the copy, started again whatever
      dc stop "$stop" >/dev/null
      archive_volume "$volume" "$dest" || { dc start "$stop" >/dev/null; return 1; }
      dc start "$stop" >/dev/null
    else
      archive_volume "$volume" "$dest"
    fi
  done
}

# the complete folder, encrypted, off the server; 1 when it should have been copied and was not
copy_offsite() {
  local dest=$1 target=$2
  if ! offsite_env; then
    echo "none: BACKUP_R2_* / BACKUP_CRYPT_PASSWORD not set or rclone missing (DEPLOY.md « Backups »)" >"$dest/offsite.txt"
    log "WARNING: no off-server copy (BACKUP_R2_* / BACKUP_CRYPT_PASSWORD not set, or rclone missing)"
    return 0
  fi
  log "copy off the server, encrypted: offsite:$target"
  if rclone copy --checksum --exclude offsite.txt "$dest" "offsite:$target"; then
    echo "offsite:$target" >"$dest/offsite.txt"
    return 0
  fi
  echo "FAILED: offsite:$target" >"$dest/offsite.txt"
  log "ERROR: the off-server copy failed; the local backup is complete"
  return 1
}

manifest() {
  local dest=$1 kind=$2
  {
    echo "kind=$kind"
    echo "taken_at=$(date -u +%FT%TZ)"
    echo "release=$(basename "$(readlink -f "$RENE_ROOT/current")")"
    echo "demo_now=$(env_get DEMO_NOW)"
    dc config --images | sort | sed 's/^/image=/'
  } >"$dest/manifest.txt"
  (cd "$dest" && shopt -s nullglob && sha256sum -- *.dump *.tar >SHA256SUMS)
}

prune() {
  find "$RENE_SHARED/backups/daily" -mindepth 1 -maxdepth 1 -type d -mtime +"$KEEP_DAILY_DAYS" -exec rm -rf -- {} +
  find "$RENE_SHARED/backups/weekly" -mindepth 1 -maxdepth 1 -type d -mtime +"$KEEP_WEEKLY_DAYS" -exec rm -rf -- {} +
  find "$RENE_SHARED/backups/pre-deploy" -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' | sort -rn |
    tail -n +$((KEEP_PRE_DEPLOY + 1)) | cut -d' ' -f2- | xargs -r rm -rf --
}

main() {
  local kind=${1:-} label dest
  case "$kind" in
    daily) label=$(date -u +%Y%m%dT%H%M%SZ) ;;
    pre-deploy) label=${2:?usage: backup.sh pre-deploy <sha>} ;;
    golden) label=${2:-golden} ;;
    *) die "usage: backup.sh daily | pre-deploy <sha> | golden [label]" ;;
  esac
  [[ "$label" =~ ^[A-Za-z0-9._-]+$ ]] || die "label: letters, digits, . _ - only"
  dest=$RENE_SHARED/backups/$kind/$label
  [[ "$kind" == golden && -e "$dest" ]] && mv -T "$dest" "$dest.previous.$(date -u +%Y%m%dT%H%M%SZ)"
  mkdir -p "$dest.part"
  chmod 700 "$dest.part" # dumps hold the sign-in's password hashes and the Plane API token
  trap 'rm -rf -- "$dest.part"' ERR

  dump_databases "$dest.part"
  if [[ "$kind" != pre-deploy ]]; then archive_volumes "$dest.part"; fi
  manifest "$dest.part" "$kind"
  rm -rf -- "$dest"
  mv -T "$dest.part" "$dest" # complete or absent: a failed backup never looks like a good one
  trap - ERR

  if [[ "$kind" == daily && "$(date -u +%u)" == 7 ]]; then
    mkdir -p "$RENE_SHARED/backups/weekly"
    cp -al "$dest" "$RENE_SHARED/backups/weekly/$label" # hard links: no second copy on disk
  fi
  local offsite=0
  if [[ "$kind" != pre-deploy ]]; then
    copy_offsite "$dest" "$kind/$label" || offsite=1
  fi
  prune
  log "backup $kind/$label done ($(du -sh "$dest" | cut -f1))"
  return "$offsite"
}

mkdir -p "$RENE_SHARED"/backups/{daily,weekly,pre-deploy,golden}
main "$@"
