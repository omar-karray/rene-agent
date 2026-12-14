#!/usr/bin/env bash
# Deploy René on the server, as `deployer` (docs/DEPLOY.md). Images are built and pushed by CI (cd.yml); this
# script never builds. The release folder holds the repo at that commit (CI sends it with `git archive`).
#
#   deploy.sh activate <sha>   pull the <sha> images, back up both databases, migrate, switch, health check;
#                              on a failed check: back to the previous release automatically, exit 1
#   deploy.sh rollback         back to the previous release (images by their tag, already on the server)
#   deploy.sh status           current and previous tags, services, the last deploys
#
# Env: DEPLOY_ACTOR (who asked: the CI actor or a person), RENE_ROOT (default /srv/rene).
# Database migrations are NOT reverted by a rollback: each activation dumps both databases first
# (backups/pre-deploy/<sha>), and docs/DEPLOY.md « Rollback » says when to restore that dump.
set -euo pipefail
# shellcheck source=infra/prod/lib.sh
source "$(dirname "$(readlink -f "$0")")/lib.sh"

KEEP_RELEASES=5
WAIT_S=300
ACTOR=${DEPLOY_ACTOR:-${SUDO_USER:-$(id -un)}}

record() { printf '%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$ACTOR" "$1" "$2" >>"$RENE_SHARED/deploys.log"; }

# shellcheck disable=SC2015 # basename cannot fail
tag_of() { [[ -L "$1" ]] && basename "$(readlink -f "$1")" || echo none; }

preflight() {
  [[ "$(id -un)" != root ]] || die "run as deployer, not root"
  [[ -f "$RENE_SHARED/.env" ]] || die "$RENE_SHARED/.env is missing (docs/DEPLOY.md step 6)"
  env_check_duplicates
}

# René's sign-in accounts (ADR-122), on the release's image, after its migration and before the switch: Authelia's
# users file, when it is still on the server, brings the accounts René lacks (its argon2id digests verify as they are:
# everyone keeps their password; an account René has already is never changed); then at least one enabled admin
# must exist, or the switch would let nobody act. A failure here stops the deploy with the old release still running.
# The import runs once: a successful one leaves `users.yml.imported-<date>` beside the file, and the file itself stays
# where it is, because a rollback to v2.0.0-beta.1 (deploy.sh's own, on a failed health check, or by hand) mounts it
# for Authelia; the release after the seal deletes shared/authelia/ (ADR-122). An e-mail clash stops the import
# before it writes anything, and the deploy with it.
accounts_ready() {
  local sha=$1 release=$2 users=$RENE_SHARED/authelia/users.yml imported
  imported=$(compgen -G "$users.imported-*" || true)
  if [[ -f "$users" && -z "$imported" ]]; then
    log "sign-in accounts: import Authelia's users file (the accounts René lacks)"
    RENE_TAG=$sha dc_in "$release" run --rm --no-deps -T copilot-api python -m app.auth.accounts import - <"$users"
    : >"$users.imported-$(date -u +%Y%m%d)"
  elif [[ -n "$imported" ]]; then
    log "sign-in accounts: Authelia's users file imported already ($(basename "${imported%%$'\n'*}"))"
  fi
  RENE_TAG=$sha dc_in "$release" run --rm --no-deps -T copilot-api python -m app.auth.accounts check \
    || die "no enabled admin account: DEPLOY.md « Accounts » (python -m app.auth.accounts add)"
}

# the folders the console writes into live in shared/: seeded once from the first release that has them
seed_shared_dirs() {
  local release=$1 d
  for d in seed/review seed/generated evals/assistant/sets; do
    if [[ ! -d "$RENE_SHARED/$d" ]]; then
      mkdir -p "$RENE_SHARED/$d"
      if [[ -d "$release/$d" ]]; then cp -a "$release/$d/." "$RENE_SHARED/$d/"; fi
    fi
  done
}

# The golden question sets (TC.19, ADR-074) are the lead's, in git: every release brings its own into the shared
# sets folder, replacing the copy there, so production benches the release's version. The console reads them and
# refuses to edit them (`provider: golden`, read-only); the sets it writes in production have other ids and stay.
# The folder belongs to the API's user once a switch has handed it over (shared_dirs_writable), so deployer cannot
# write into it: the copy runs as root in the release's own API image, which hands the files back to `copilot`.
ship_golden_sets() {
  local sha=$1 release=$2
  # shellcheck disable=SC2016 # expanded by the container's shell, not this one
  RENE_TAG=$sha dc_in "$release" run --rm --no-deps -T -u root \
    -v "$release/evals/assistant/sets:/golden:ro" copilot-api sh -c '
      n=0
      for f in /golden/qs-*.yaml; do
        if [ -f "$f" ] && grep -qx "provider: golden" "$f"; then cp -f "$f" /repo/evals/assistant/sets/ && n=$((n + 1)); fi
      done
      chown -R copilot:copilot /repo/evals/assistant/sets
      echo "golden question sets shipped: $n"'
}

health() {
  local domain staging=() code
  domain=$(env_get PUBLIC_DOMAIN)
  ops_get copilot.localhost /api/health/live || { log "copilot-api: no answer"; return 1; }
  ops_get copilot.localhost / || { log "copilot-web: no answer"; return 1; }
  ops_get plane.localhost /api/instances/ || { log "plane-api: no answer"; return 1; }
  ops_get mail.localhost '/api/v1/messages?limit=1' || { log "mailpit: no answer"; return 1; }
  # the public side, on this machine: TLS (staging certificates are not trusted), the open probe, the gate
  [[ "$(env_get ACME_CA_SERVER)" == *staging* ]] && staging=(--insecure)
  curl -fsS -o /dev/null "${staging[@]}" --resolve "app.$domain:443:127.0.0.1" \
    "https://app.$domain/api/health/live" || { log "public probe: no answer (TLS or route)"; return 1; }
  code=$(curl -s -o /dev/null -w '%{http_code}' "${staging[@]}" --resolve "app.$domain:443:127.0.0.1" \
    "https://app.$domain/")
  # without a session the gate answers a redirect to René's sign-in page (or 401): never the page itself
  [[ "$code" =~ ^(302|303|401)$ ]] || { log "the gate: app.<domain>/ answered $code without a session"; return 1; }
}

# Called as an `if` condition, where `set -e` does not apply: every step returns on failure by itself.
switch_to() { # <release dir>: current points to it, RENE_TAG follows, the stack converges and must be healthy
  local release=$1
  ln -sfn "$release" "$RENE_ROOT/current" || return 1
  env_set RENE_TAG "$(basename "$release")" || return 1
  dc up -d --remove-orphans || return 1
  # shellcheck disable=SC2046 # one word per service
  dc up -d --wait --wait-timeout "$WAIT_S" $(long_running) || return 1
  shared_dirs_writable || return 1
  health
}

# The folders the console writes into (shared/, mounted read-write) are created by deployer (uid 1000), but the API
# runs as `copilot` (api/Dockerfile): handed to it at every switch, or the generator, the review and the question
# sets fail with « Permission denied ». Done inside the API container as root (deployer cannot chown), by name: the
# image's user and group resolve there.
shared_dirs_writable() {
  dc exec -T -u root copilot-api chown -R copilot:copilot \
    /repo/seed/generated /repo/seed/review /repo/evals/assistant/sets || return 1
  log "shared folders handed to the API's user (copilot)"
}

activate() {
  local sha=$1 release=$RENE_ROOT/releases/$1 old
  [[ "$sha" =~ ^[0-9a-f]{7,40}$ ]] || die "not a commit sha: $sha"
  [[ -f "$release/docker-compose.yml" ]] || die "$release is not a release folder (CI unpacks it first)"
  preflight
  ln -sfn "$RENE_SHARED/.env" "$release/.env"
  seed_shared_dirs "$release"
  old=$(tag_of "$RENE_ROOT/current")
  log "deploy $old -> $sha (by $ACTOR)"

  log "pull the images of $sha"
  # A pull may fail when René's images were loaded without a registry (release.sh load): what matters is that every
  # image of the release is on this server once the pull is done, and a missing one stops the deploy here.
  RENE_TAG=$sha dc_in "$release" pull --quiet --ignore-pull-failures || true
  local image images
  images=$(RENE_TAG=$sha dc_in "$release" config --images) || die "docker compose cannot read the release $sha"
  [[ -n "$images" ]] || die "the release $sha names no image"
  for image in $images; do
    docker image inspect "$image" >/dev/null 2>&1 \
      || die "image $image is not on this server: its pull failed and it was not loaded (release.sh load)"
  done
  ship_golden_sets "$sha" "$release"

  if [[ "$old" != none ]]; then
    log "dump both databases before migrating (backups/pre-deploy/$sha)"
    "$release/infra/prod/backup.sh" pre-deploy "$sha"
  fi

  log "migrate (the new image, before the switch)"
  RENE_TAG=$sha dc_in "$release" up -d --wait postgres
  RENE_TAG=$sha dc_in "$release" run --rm --no-deps -T copilot-api python -m app.db.migrate
  accounts_ready "$sha" "$release"

  [[ "$old" != none ]] && ln -sfn "$(readlink -f "$RENE_ROOT/current")" "$RENE_ROOT/previous"
  log "switch to $sha and wait until healthy"
  if switch_to "$release"; then
    record "deploy $old -> $sha" ok
    log "deployed $sha"
    prune
    return 0
  fi
  record "deploy $old -> $sha" failed
  if [[ "$old" == none ]]; then
    die "first deploy failed: nothing to roll back to (docker compose logs; DEPLOY.md « First deploy »)"
  fi
  log "health check failed: rolling back to $old"
  if switch_to "$RENE_ROOT/releases/$old"; then
    record "rollback $sha -> $old" ok
    die "deploy of $sha failed, $old is back. Migrations stay applied: see DEPLOY.md « Rollback »"
  fi
  record "rollback $sha -> $old" failed
  die "rollback to $old failed too: DEPLOY.md « Rollback », by hand"
}

rollback() {
  preflight
  [[ -L "$RENE_ROOT/previous" ]] || die "no previous release"
  local from to
  from=$(tag_of "$RENE_ROOT/current")
  to=$(tag_of "$RENE_ROOT/previous")
  log "rollback $from -> $to (by $ACTOR)"
  ln -sfn "$(readlink -f "$RENE_ROOT/current")" "$RENE_ROOT/previous.tmp"
  if switch_to "$RENE_ROOT/releases/$to"; then
    mv -T "$RENE_ROOT/previous.tmp" "$RENE_ROOT/previous"
    record "rollback $from -> $to" ok
    log "rolled back to $to"
  else
    rm -f "$RENE_ROOT/previous.tmp"
    record "rollback $from -> $to" failed
    die "rollback failed: docker compose ps / logs"
  fi
}

# keep the last releases (never current nor previous) and drop images no container uses
prune() {
  local keep=() dir
  keep+=("$(readlink -f "$RENE_ROOT/current")")
  [[ -L "$RENE_ROOT/previous" ]] && keep+=("$(readlink -f "$RENE_ROOT/previous")")
  while IFS= read -r dir; do
    [[ " ${keep[*]} " == *" $dir "* ]] && continue
    rm -rf -- "$dir"
  done < <(find "$RENE_ROOT/releases" -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' | sort -rn |
    tail -n +$((KEEP_RELEASES + 1)) | cut -d' ' -f2-)
  docker image prune --force --filter "until=168h" >/dev/null
}

status() {
  echo "current:  $(tag_of "$RENE_ROOT/current")"
  echo "previous: $(tag_of "$RENE_ROOT/previous")"
  dc ps --format 'table {{.Service}}\t{{.Status}}'
  echo
  tail -n 10 "$RENE_SHARED/deploys.log" 2>/dev/null || true
}

case "${1:-}" in
  activate) activate "${2:?usage: deploy.sh activate <sha>}" ;;
  rollback) rollback ;;
  status) status ;;
  *) die "usage: deploy.sh activate <sha> | rollback | status" ;;
esac
