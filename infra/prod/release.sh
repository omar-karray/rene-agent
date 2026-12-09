#!/usr/bin/env bash
# Release René: CircleCI's deploy job runs it on `main` (.circleci/config.yml), and a person runs it from a Mac when
# CI is down or too slow (docs/DEPLOY.md « Releasing from a machine »). Run from the repo, never on the server.
#
#   release.sh images            build René's two images at HEAD for the server's platform and push them
#   release.sh ship <ssh-host>   send the repo at HEAD to the server and run deploy.sh activate there
#   release.sh all <ssh-host>    both, in that order
#   release.sh load <ssh-host>   no registry: build the two images here and load them on the server over ssh
#                                (docker save | docker load), under the same names, so deploy.sh finds them
#   release.sh offline <ssh-host> load, then ship
#
# The images: <RENE_REGISTRY>/rene-api and rene-web, tagged with the full commit sha (what deploy.sh runs) and
# `main`, built for RENE_PLATFORM (linux/arm64: the server is a Hetzner CAX, ARM64; a Mac with Apple silicon
# builds it natively). Only a clean tree is released: the tag must name exactly what is built.
#
# Env: RENE_REGISTRY (e.g. ghcr.io/<github-owner>, required), RENE_PLATFORM (default linux/arm64), DEPLOY_ACTOR
# (who asked, in the deploy log; default release:<local user>).
# The registry login is the person's, done once beforehand: `docker login ghcr.io -u <owner> --password-stdin`
# with a token allowed to write packages. <ssh-host> is the person's SSH alias for `deployer` on the server
# (over the tailnet); the server's name and address are never written in the repo.
set -euo pipefail

PLATFORM=${RENE_PLATFORM:-linux/arm64}
PARTS=(api web)

log() { printf '%s  %s\n' "$(date -u +%H:%M:%S)" "$*" >&2; }
die() {
  log "ERROR: $*"
  exit 1
}

cd "$(git rev-parse --show-toplevel)"
[[ -z "$(git status --porcelain --untracked-files=no)" ]] || die "uncommitted changes: commit first, the tag must name what is built"
SHA=$(git rev-parse HEAD)

images() {
  local registry=${RENE_REGISTRY:?set RENE_REGISTRY, e.g. ghcr.io/<github-owner>}
  for part in "${PARTS[@]}"; do
    local image="$registry/rene-$part"
    log "build and push $image:$SHA ($PLATFORM)"
    docker buildx build "$part" \
      --platform "$PLATFORM" \
      --tag "$image:$SHA" --tag "$image:main" \
      --label "org.opencontainers.image.revision=$SHA" \
      --push
  done
}

load() {
  local host=${1:?usage: release.sh load <ssh-host>} registry=${RENE_REGISTRY:?set RENE_REGISTRY, e.g. ghcr.io/<github-owner>}
  local images=() part
  for part in "${PARTS[@]}"; do
    local image="$registry/rene-$part:$SHA"
    log "build $image ($PLATFORM), kept here"
    docker buildx build "$part" --platform "$PLATFORM" --tag "$image" \
      --label "org.opencontainers.image.revision=$SHA" --load
    images+=("$image")
  done
  log "load ${#images[@]} images on $host"
  docker save "${images[@]}" | gzip -1 | ssh "$host" 'gunzip | docker load --quiet'
}

# shellcheck disable=SC2029 # the sha and the person's name expand here on purpose, before the command is sent
ship() {
  local host=${1:?usage: release.sh ship <ssh-host>}
  log "send the release $SHA to $host"
  git archive --format=tar "$SHA" | ssh "$host" "mkdir -p /srv/rene/releases/$SHA && tar -x -C /srv/rene/releases/$SHA"
  log "deploy.sh activate $SHA"
  ssh "$host" "DEPLOY_ACTOR=${DEPLOY_ACTOR:-release:$(id -un)} bash /srv/rene/releases/$SHA/infra/prod/deploy.sh activate $SHA"
}

case "${1:-}" in
  images) images ;;
  ship) ship "${2:-}" ;;
  all)
    images
    ship "${2:-}"
    ;;
  load) load "${2:-}" ;;
  offline)
    load "${2:-}"
    ship "${2:-}"
    ;;
  *) die "usage: release.sh images | ship <ssh-host> | all <ssh-host> | load <ssh-host> | offline <ssh-host>" ;;
esac
