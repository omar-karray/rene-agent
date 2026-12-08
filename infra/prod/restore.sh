#!/usr/bin/env bash
# Restore a backup made by backup.sh, as `deployer` (docs/DEPLOY.md « Restore »).
#
#   restore.sh verify <backup dir>   the dumps restored into THROWAWAY Postgres containers (no network, removed
#                                    after), checksums checked, rows counted, the archives read (silo: its
#                                    buckets and object counts). Touches nothing live: run it after every change
#                                    to the backups, and monthly (DEPLOY.md « Test the restore »).
#   restore.sh fetch <kind>/<label>  the off-server copy (decrypted by rclone) into backups/<kind>/<label>, then
#                                    verify: a new server, or a disk lost (DEPLOY.md « Restore »)
#   restore.sh full <backup dir>     replace the live state with the backup: both databases (drop, create,
#                                    pg_restore), the volumes (silo's objects included), Plane's cache flushed and
#                                    its queue purged. Asks to type "restore".
#   restore.sh golden [label]        the server's `make demo-reset` (rule 13): `full` on backups/golden/<label>,
#                                    refused when the release or DEMO_NOW differ from the bake's
#   --yes                            (after the command) no question; for golden, also accepts a release change
set -Eeuo pipefail
# shellcheck source=infra/prod/lib.sh
source "$(dirname "$(readlink -f "$0")")/lib.sh"

YES=false
COPILOT_TABLES=(feedback feedback_need theme request run score story chat_thread knowledge_chunk activity_event)

manifest_get() { grep -m1 "^$2=" "$1/manifest.txt" | cut -d= -f2- || true; }

check_files() {
  local dir=$1
  [[ -f "$dir/manifest.txt" && -f "$dir/SHA256SUMS" ]] || die "$dir is not a complete backup"
  (cd "$dir" && sha256sum --quiet -c SHA256SUMS) || die "checksums differ in $dir: do not restore it"
  log "checksums ok ($(manifest_get "$dir" kind), taken $(manifest_get "$dir" taken_at))"
}

image_of() { dc config --format json | python3 -c "import json,sys; print(json.load(sys.stdin)['services']['$1']['image'])"; }

counts_sql() {
  local t sep=""
  printf 'select '
  for t in "$@"; do
    printf "%s'%s=' || (select count(*) from %s)" "$sep" "$t" "$t"
    sep=" || ' ' || "
  done
}

# ── verify: throwaway containers, nothing live ──────────────────────────────────────────────────────────
verify_one() { # <dump> <image> <tables…>
  local dump=$1 image=$2 name status=0 i
  shift 2
  name=rene-restore-test-$$-$RANDOM
  docker run -d --rm --name "$name" --network none -e POSTGRES_PASSWORD=verify -e POSTGRES_DB=verify \
    --pull never "$image" >/dev/null
  for ((i = 0; i < 60; i++)); do
    docker exec "$name" pg_isready -U postgres -d verify -q 2>/dev/null && break
    sleep 1
  done
  {
    docker exec -i "$name" pg_restore -U postgres -d verify --no-owner --no-privileges --exit-on-error \
      --single-transaction <"$dump" &&
      docker exec "$name" psql -U postgres -d verify -tA -c "$(counts_sql "$@")"
  } || status=$?
  docker rm -f "$name" >/dev/null 2>&1 || true
  return "$status"
}

verify() {
  local dir=$1
  check_files "$dir"
  log "copilot.dump into a throwaway $(image_of postgres)"
  verify_one "$dir/copilot.dump" "$(image_of postgres)" "${COPILOT_TABLES[@]}"
  log "plane.dump into a throwaway $(image_of plane-db)"
  verify_one "$dir/plane.dump" "$(image_of plane-db)" issues intake_issues issue_comments api_tokens projects
  local tar bucket
  for tar in "$dir"/*.tar; do
    [[ -e "$tar" ]] || continue
    tar -tf "$tar" >/dev/null || die "$(basename "$tar") is not a readable archive"
    log "$(basename "$tar"): readable, $(tar -tf "$tar" | wc -l) entries"
  done
  if [[ -f "$dir/silodata.tar" ]]; then # silo keeps one folder per object, with its xl.meta: count them per bucket
    for bucket in $(tar -tf "$dir/silodata.tar" | awk -F/ 'NF > 2 && $2 !~ /^\./ { print $2 }' | sort -u); do
      log "  silo bucket $bucket: $(tar -tf "$dir/silodata.tar" | grep -c "^\./$bucket/.*/xl\.meta$") objects"
    done
  fi
  log "off-server copy: $(cat "$dir/offsite.txt" 2>/dev/null || echo 'none (pre-deploy backups stay on this disk)')"
  log "verify ok: compare the counts with the live ones (DEPLOY.md « Test the restore »)"
}

# ── fetch: the off-server copy back onto this disk ───────────────────────────────────────────────────────
fetch() {
  local target=$1 dest
  [[ "$target" =~ ^(daily|weekly|golden)/[A-Za-z0-9._-]+$ ]] || die "fetch <kind>/<label>, e.g. daily/20261208T033000Z"
  offsite_env || die "BACKUP_R2_* / BACKUP_CRYPT_PASSWORD not set in .env, or rclone missing"
  dest=$RENE_SHARED/backups/$target
  [[ ! -e "$dest" ]] || die "$dest exists already: verify it, or move it aside"
  mkdir -p "$dest.part" && chmod 700 "$dest.part"
  log "rclone copy offsite:$target -> $dest (decrypted)"
  rclone copy --checksum "offsite:$target" "$dest.part"
  mv -T "$dest.part" "$dest"
  verify "$dest"
}

# ── full: the live state replaced ───────────────────────────────────────────────────────────────────────
restore_db() { # <service> <dump>
  # shellcheck disable=SC2016 # expanded by the container's shell
  dc exec -T "$1" sh -c 'psql -U "$POSTGRES_USER" -d postgres -q -v ON_ERROR_STOP=1 \
      -c "DROP DATABASE IF EXISTS \"$POSTGRES_DB\" WITH (FORCE)" -c "CREATE DATABASE \"$POSTGRES_DB\"" \
    && pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --exit-on-error --single-transaction' <"$2"
}

restore_volume() { # <volume> <tar>
  docker run --rm -i --pull never --network none -v "${RENE_PROJECT}_$1:/v" "$(image_of postgres)" \
    sh -c 'find /v -mindepth 1 -delete && tar -C /v -xf -' <"$2"
}

confirm() {
  $YES && return 0
  local answer
  read -r -p "This REPLACES the live data with $1. Type \"restore\" to go on: " answer
  [[ "$answer" == restore ]] || die "aborted"
}

full() {
  local dir=$1 volume
  check_files "$dir"
  confirm "$dir"
  local started
  started=$(date +%s)
  # shellcheck disable=SC2064 # the list is fixed now
  trap "log 'restore failed: starting the services again'; dc up -d ${WRITERS[*]} >/dev/null 2>&1 || true" ERR
  log "stop ${WRITERS[*]}"
  dc stop "${WRITERS[@]}" >/dev/null
  log "restore copilot"
  restore_db postgres "$dir/copilot.dump"
  log "restore plane"
  restore_db plane-db "$dir/plane.dump"
  for volume in "${VOLUMES[@]}"; do
    [[ -f "$dir/$volume.tar" ]] || continue
    log "restore volume $volume"
    restore_volume "$volume" "$dir/$volume.tar"
  done
  log "flush Plane's cache, purge its task queue (nothing queued after the backup fires into the restored state)"
  dc exec -T plane-redis valkey-cli FLUSHALL >/dev/null
  dc exec -T plane-mq rabbitmqctl -q purge_queue -p plane celery >/dev/null || true
  trap - ERR
  log "start and wait until healthy"
  # shellcheck disable=SC2046
  dc up -d --wait --wait-timeout 300 $(long_running)
  dc restart plane-live >/dev/null
  # the API's runtime switches back to the .env defaults, through its own routes (as demo_state.py does)
  local replay=false
  [[ "$(env_get LLM_PROVIDER)" == replay ]] && replay=true
  curl -fsS -o /dev/null -X PUT -H 'Host: copilot.localhost' -H 'Content-Type: application/json' \
    -d "{\"on\": $replay}" "$OPS_URL/api/llm/replay"
  curl -fsS -o /dev/null -X PUT -H 'Host: copilot.localhost' -H 'Content-Type: application/json' \
    -d '{"backend": "s3"}' "$OPS_URL/api/storage/active"
  log "restored in $(($(date +%s) - started)) s; rows now:"
  # shellcheck disable=SC2016
  dc exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tA' <<<"$(counts_sql "${COPILOT_TABLES[@]}")"
  ops_get copilot.localhost /api/health/live && log "copilot-api answers"
}

golden() {
  local dir=$RENE_SHARED/backups/golden/${1:-golden} baked current
  [[ -d "$dir" ]] || die "no golden state at $dir: bake one first (backup.sh golden)"
  baked=$(manifest_get "$dir" demo_now)
  current=$(env_get DEMO_NOW)
  [[ "$baked" == "$current" ]] || die "DEMO_NOW is '$current', the bake's is '$baked': set it back in .env (rule 13)"
  if [[ "$(manifest_get "$dir" release)" != "$(basename "$(readlink -f "$RENE_ROOT/current")")" ]] && ! $YES; then
    die "the bake was made on release $(manifest_get "$dir" release): bake again, or --yes to restore it anyway"
  fi
  YES=true # the demo reset is the request: no question
  full "$dir"
}

[[ " $* " == *" --yes "* ]] && YES=true
args=()
for a in "$@"; do [[ "$a" == --yes ]] || args+=("$a"); done
case "${args[0]:-}" in
  verify) verify "${args[1]:?usage: restore.sh verify <backup dir>}" ;;
  fetch) fetch "${args[1]:?usage: restore.sh fetch <kind>/<label>}" ;;
  full) full "${args[1]:?usage: restore.sh full <backup dir>}" ;;
  golden) golden "${args[1]:-}" ;;
  *) die "usage: restore.sh verify <dir> | fetch <kind>/<label> | full <dir> | golden [label]  [--yes]" ;;
esac
