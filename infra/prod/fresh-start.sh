#!/usr/bin/env bash
# The beta's fresh start, as `deployer` in /srv/rene/current (docs/DEPLOY.md « Fresh start »): the data wiped,
# the sign-in and the console's configuration kept, the seed's input put back. The owner then runs ingest,
# analysis and prioritization from the console.
#
#   fresh-start.sh plan            what each store holds and what would be deleted and kept, with counts;
#                                  changes nothing
#   fresh-start.sh run [--ingest]  asks to type "fresh start", then:
#       1. a backup of everything (backup.sh golden pre-fresh-start-<time>: never pruned, copied off the
#          server; each run its own, so after a failed run the first, pre-wipe one is still there)
#       2. the wipe (python -m app.console.fresh_start wipe): Plane (every work item, intake ticket and comment
#          but the seed's), Mailpit (every message), storage (René's prefixes, never Plane's bucket), René's
#          database (every table but the sign-in's and the console's configuration, one transaction,
#          sequences restarted, sessions included: everyone signs in again)
#       3. the question sets written in the console moved aside (shared/evals/assistant/
#          sets-before-fresh-start-<time>/; the golden sets stay): files, outside the backup
#       4. the seed (python -m app.seed.load: accounts, storage, Mailpit, Plane)
#       5. the knowledge index rebuilt (René's search_docs); a failure there is a warning: rerun it from the
#          console's Knowledge card or `docker compose exec copilot-api python -m app.console.knowledge index`
#       6. copilot-api restarted (nothing kept in its memory from before), then, with --ingest, the ingest
#          step (Flux shows the feedback « à lire »)
#       7. the counts after, and a line in deploys.log
# Going back: restore.sh full on the FIRST backups/golden/pre-fresh-start-<time> (the one before any wipe), and
# the sets folder moved back.
#
# Refused (nothing changed) when: the .env's DEMO_NOW is not the one the running API reads (the seed would date
# the dataset on one clock and the screens read another), a run is going on, the database has a table no list
# names or lacks one (migrate), a Plane deletion would take a seed item with it, a store does not answer.
set -Eeuo pipefail
# shellcheck source=infra/prod/lib.sh
source "$(dirname "$(readlink -f "$0")")/lib.sh"

HERE=$(dirname "$(readlink -f "$0")")
ACTOR=${DEPLOY_ACTOR:-${SUDO_USER:-$(id -un)}}
CONFIRMATION="fresh start"
# each run its own backup, never moved nor pruned: a second run after a failed one keeps the first, pre-wipe one
BACKUP_LABEL=pre-fresh-start-$(date -u +%Y%m%dT%H%M%SZ)
BACKUP_DIR=$RENE_SHARED/backups/golden/$BACKUP_LABEL
SETS=$RENE_SHARED/evals/assistant/sets
STARTED=false

record() { printf '%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$ACTOR" "$1" "$2" >>"$RENE_SHARED/deploys.log"; }

on_exit() {
  local status=$?
  if $STARTED && ((status != 0)); then
    record "fresh-start (backup $BACKUP_DIR)" failed
    log "fresh start FAILED (exit $status): every step is idempotent, run it again once the cause is fixed;" \
      "or go back: restore.sh full $BACKUP_DIR"
  fi
}
trap on_exit EXIT

# Every docker compose call here reads /dev/null, never this script's stdin: an exec or a run forwards its
# stdin to the container and would swallow the typed confirmation (or the line piped in) before `confirm`.
# a module of René's API, in its running container (as `make seed` does): the same .env, the same clock
api() { dc exec -T copilot-api python -m "$@" </dev/null; }

# The seed dates the dataset from DEMO_NOW (else the real clock) and the screens read the same value: the
# running API's must be the .env's, or the data and the screens would disagree (rule 13). Prints the problem;
# nothing when the two agree.
clock_problem() {
  local file running
  file=$(env_get DEMO_NOW)
  # shellcheck disable=SC2016 # expanded by the container's shell
  if ! running=$(dc exec -T copilot-api sh -c 'printf %s "${DEMO_NOW:-}"' </dev/null); then
    echo "copilot-api is not running: start the stack first (docker compose up -d)"
  elif [[ "$file" != "$running" ]]; then
    echo "DEMO_NOW is '$file' in .env but '$running' in the running API: docker compose up -d copilot-api" \
      "(it reads the .env again), then run this again"
  fi
}

preflight() {
  [[ "$(id -un)" != root ]] || die "run as deployer, not root"
  [[ -f "$RENE_SHARED/.env" ]] || die "$RENE_SHARED/.env is missing"
  env_check_duplicates
}

# the sets the console wrote (a golden set says `provider: golden`, shipped by each release: kept)
console_sets() {
  local f
  [[ -d "$SETS" ]] || return 0
  while IFS= read -r f; do
    grep -qx 'provider: golden' "$f" || printf '%s\n' "$f"
  done < <(find "$SETS" -mindepth 1 -maxdepth 2 -type f -name 'qs-*.yaml' | sort)
}

sets_line() {
  local mine golden
  mine=$(console_sets | grep -c . || true)
  golden=$(($(find "$SETS" -mindepth 1 -maxdepth 2 -type f -name 'qs-*.yaml' 2>/dev/null | wc -l) - mine))
  echo "question sets: move aside the $mine the console wrote (to shared/evals/assistant/sets-before-fresh-start-<time>/," \
    "outside the backup); keep the $golden golden ones"
}

# The sets folder belongs to the API's user once a deploy has handed it over (deploy.sh shared_dirs_writable), so
# deployer cannot move files out of it: the move runs as root in the release's API image, the shared assistant
# folder mounted whole (the sets folder and the one beside it that receives them).
move_sets_aside() {
  local name n
  name=sets-before-fresh-start-$(date -u +%Y%m%dT%H%M%SZ)
  [[ -d "$SETS" ]] || { log "question sets: none to move aside"; return 0; }
  # shellcheck disable=SC2016 # expanded by the container's shell
  n=$(dc run --rm --no-deps -T -u root -v "$RENE_SHARED/evals/assistant:/assistant" copilot-api sh -c '
    aside=/assistant/$1 n=0 list=$(mktemp)
    find /assistant/sets -mindepth 1 -maxdepth 2 -type f -name "qs-*.yaml" | sort >"$list"
    while IFS= read -r f; do
      grep -qx "provider: golden" "$f" && continue
      rel=${f#/assistant/sets/}
      mkdir -p "$aside/$(dirname "$rel")" && mv -- "$f" "$aside/$rel" && n=$((n + 1))
    done <"$list"
    rm -f "$list"
    find /assistant/sets -mindepth 1 -maxdepth 1 -type d -empty -delete
    echo "$n"' sh "$name" </dev/null)
  if ((n > 0)); then
    log "question sets moved aside: $n, to $RENE_SHARED/evals/assistant/$name"
  else
    log "question sets: none to move aside"
  fi
}

backup_first() {
  log "backup of everything first: backups/golden/$BACKUP_LABEL (never pruned)"
  if ! "$HERE/backup.sh" golden "$BACKUP_LABEL"; then
    # backup.sh exits 1 when only the off-server copy failed: the local backup is complete, which is enough here
    [[ -f "$BACKUP_DIR/SHA256SUMS" && "$(cat "$BACKUP_DIR/offsite.txt" 2>/dev/null)" == FAILED:* ]] \
      || die "the backup failed: nothing was changed"
    log "WARNING: the off-server copy failed; the backup on this disk is complete ($BACKUP_DIR)"
  fi
}

confirm() {
  local answer
  # no input at all (end of stdin) reads as an empty answer: aborted, with the message
  read -r -p "This DELETES the beta's data (backup first). Type \"$CONFIRMATION\" to go on: " answer || answer=
  [[ "$answer" == "$CONFIRMATION" ]] || die "aborted: nothing was changed"
}

plan() {
  preflight
  local status=0 problem
  problem=$(clock_problem)
  if [[ -n "$problem" ]]; then
    echo "REFUSED for a run: $problem"
    [[ "$problem" == "copilot-api is not running"* ]] && return 1
    status=3
  fi
  api app.console.fresh_start plan || status=$?
  echo
  sets_line
  echo "kept as they are: the sign-in's accounts, the console's providers, models and assignments, the seed"
  echo "generator's batches (shared/seed/review, shared/seed/generated), Plane's labels, the .env"
  echo "before the wipe: a backup to backups/golden/pre-fresh-start-<time>; after: the seed, the knowledge" \
    "index, copilot-api restarted"
  return "$status"
}

run() {
  local ingest=false
  case "${1:-}" in
    --ingest) ingest=true ;;
    "") ;;
    *) die "usage: fresh-start.sh run [--ingest]" ;;
  esac
  preflight
  local problem
  problem=$(clock_problem)
  [[ -z "$problem" ]] || die "$problem"
  api app.console.fresh_start plan || die "refused: see the reasons above; nothing was changed"
  echo
  sets_line
  echo
  confirm
  STARTED=true
  local began
  began=$(date +%s)
  backup_first
  log "wipe"
  api app.console.fresh_start wipe --yes
  move_sets_aside
  log "seed: accounts, storage, Mailpit, Plane"
  api app.seed.load
  log "knowledge index"
  api app.console.knowledge index \
    || log "WARNING: the knowledge index was not rebuilt; rerun it from the console's Knowledge card"
  log "restart copilot-api (nothing kept in memory from before the wipe)"
  dc restart copilot-api </dev/null >/dev/null
  ops_get copilot.localhost /api/health/live || die "copilot-api does not answer after its restart"
  if $ingest; then
    log "ingest"
    api app.ingest.graph
  fi
  api app.console.fresh_start counts
  record "fresh-start (backup $BACKUP_DIR)" ok
  STARTED=false
  local next="ingest, analysis, then prioritize"
  if $ingest; then next="analysis, then prioritize"; fi
  log "fresh start done in $(($(date +%s) - began)) s; next, from the console's Runs page: $next"
}

case "${1:-}" in
  plan) plan ;;
  run) run "${2:-}" ;;
  *) die "usage: fresh-start.sh plan | run [--ingest]" ;;
esac
