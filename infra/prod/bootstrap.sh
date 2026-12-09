#!/usr/bin/env bash
# Prepare the server for René, once, as root (docs/DEPLOY.md « First deploy », steps 2-5). Idempotent: a second run
# changes nothing that is already in place. NOT run by CI; run by the owner after their go.
#
#   sudo DEPLOYER_PUBKEY_FILE=/root/deployer.pub bash bootstrap.sh
#
# Env:
#   DEPLOYER_PUBKEY_FILE  the public key CI (and the owner) sign in with as `deployer` (required)
#   SWAP_SIZE             swap file size (default 4G; 2G minimum on the 8 GB plan)
#   TAILNET_IFACE         the Tailscale interface SSH stays reachable on (default tailscale0)
#
# What it does, in order:
#   1. packages: Docker Engine + compose plugin from Docker's own apt repository, unattended-upgrades, chrony,
#      ufw, rclone (the encrypted off-server copy of the backups), curl, python3 (the scripts' JSON reading)
#   2. Docker's logs rotated (json-file, 10 MB x 5 per container): `docker compose logs` stays the one place
#   3. the `deployer` user: its key, the docker group, no password, no sudo
#   4. sshd: keys only, no root login over plain SSH (Tailscale SSH stays the owner's way in as root)
#   5. swap, swappiness 10; time sync; unattended security upgrades (no automatic reboot)
#   6. ufw: 80/443 public, SSH on the tailnet only (refused to enable if Tailscale is not up: no lock-out)
#   7. /srv/rene (owner deployer, 750) and its shared/ layout; the nightly backup timer
# Note: the docker group is root-equivalent on this host; `deployer` is the account that runs the stack, nothing
# else. Docker's published ports bypass ufw: only Traefik publishes on all interfaces (compose.prod.yml).
set -euo pipefail

SWAP_SIZE=${SWAP_SIZE:-4G}
TAILNET_IFACE=${TAILNET_IFACE:-tailscale0}
RENE_ROOT=/srv/rene
CHANGED=()

log() { printf '== %s\n' "$*"; }
die() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}
changed() { CHANGED+=("$1"); }

# write a file only when its content differs; returns 0 when it changed
put_file() { # <path> <mode> (content on stdin)
  local path=$1 mode=$2 tmp
  tmp=$(mktemp)
  cat >"$tmp"
  if [[ -f "$path" ]] && cmp -s "$tmp" "$path"; then
    rm -f "$tmp"
    return 1
  fi
  install -m "$mode" "$tmp" "$path"
  rm -f "$tmp"
  changed "$path"
}

[[ $EUID -eq 0 ]] || die "run as root"
[[ -r "${DEPLOYER_PUBKEY_FILE:-}" ]] || die "set DEPLOYER_PUBKEY_FILE to the deployer's public key"
grep -qE '^(ssh-ed25519|ecdsa-sha2-nistp256|ssh-rsa) ' "$DEPLOYER_PUBKEY_FILE" || die "not an SSH public key"
# shellcheck source=/dev/null
. /etc/os-release
[[ "$ID" == ubuntu ]] || die "written for Ubuntu (found $ID)"

# ── 1. packages ───────────────────────────────────────────────────────────────────────────────────────────
log "packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -yq ca-certificates curl python3 unattended-upgrades chrony ufw rclone
install -m 0755 -d /etc/apt/keyrings
if [[ ! -s /etc/apt/keyrings/docker.asc ]]; then
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  changed docker-key
fi
put_file /etc/apt/sources.list.d/docker.sources 0644 <<EOF || true
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${UBUNTU_CODENAME:-$VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
apt-get update -q
apt-get install -yq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# ── 2. Docker's logs ──────────────────────────────────────────────────────────────────────────────────────
log "docker log rotation"
if put_file /etc/docker/daemon.json 0644 <<'EOF'; then
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "5" },
  "live-restore": true
}
EOF
  systemctl restart docker
fi
systemctl enable --now docker >/dev/null

# ── 3. the deployer user ──────────────────────────────────────────────────────────────────────────────────
log "user deployer"
if ! id deployer >/dev/null 2>&1; then
  useradd --create-home --shell /bin/bash deployer
  passwd --lock deployer >/dev/null # keys only
  changed deployer
fi
usermod -aG docker deployer
install -d -m 700 -o deployer -g deployer /home/deployer/.ssh
put_file /home/deployer/.ssh/authorized_keys 0600 <"$DEPLOYER_PUBKEY_FILE" || true
chown deployer:deployer /home/deployer/.ssh/authorized_keys

# ── 4. sshd ───────────────────────────────────────────────────────────────────────────────────────────────
log "sshd"
if put_file /etc/ssh/sshd_config.d/60-rene.conf 0644 <<'EOF'; then
# René (infra/prod/bootstrap.sh): keys only, no root over plain SSH. Tailscale SSH (the owner's way in) does not
# go through sshd. ufw keeps port 22 to the tailnet.
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
AllowUsers deployer
EOF
  sshd -t || die "sshd configuration rejected: /etc/ssh/sshd_config.d/60-rene.conf"
  systemctl try-reload-or-restart ssh # socket-activated and idle: the next connection reads the new file
fi

# ── 5. swap, time, upgrades ───────────────────────────────────────────────────────────────────────────────
log "swap ($SWAP_SIZE)"
if ! grep -qx /swapfile < <(swapon --show=NAME --noheadings); then  # not a pipe: grep -q may close it early
  [[ -f /swapfile ]] || { fallocate -l "$SWAP_SIZE" /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null; }
  swapon /swapfile
  changed swap
fi
grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >>/etc/fstab
put_file /etc/sysctl.d/60-rene.conf 0644 <<'EOF' && sysctl --system >/dev/null || true
# swap is a safety net, not working memory
vm.swappiness = 10
EOF

log "time sync"
systemctl enable --now chrony >/dev/null
timedatectl set-ntp true 2>/dev/null || true

log "unattended security upgrades"
put_file /etc/apt/apt.conf.d/20auto-upgrades 0644 <<'EOF' || true
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
EOF
# no automatic reboot: a kernel update waits for the owner (DEPLOY.md « Routine »)
put_file /etc/apt/apt.conf.d/52rene-unattended 0644 <<'EOF' || true
Unattended-Upgrade::Automatic-Reboot "false";
EOF
systemctl enable --now unattended-upgrades >/dev/null

# ── 6. firewall ───────────────────────────────────────────────────────────────────────────────────────────
log "ufw"
ip link show "$TAILNET_IFACE" >/dev/null 2>&1 || die "$TAILNET_IFACE is not up: ufw left as it is (no lock-out)"
if ! command -v tailscale >/dev/null || ! tailscale status >/dev/null 2>&1; then
  die "Tailscale is not running: ufw left as it is"
fi
ufw default deny incoming >/dev/null
ufw default allow outgoing >/dev/null
ufw allow 80/tcp comment 'Traefik: ACME + redirect' >/dev/null
ufw allow 443/tcp comment 'Traefik: René, Plane, Mailpit, Authelia' >/dev/null
ufw allow in on "$TAILNET_IFACE" to any port 22 proto tcp comment 'SSH on the tailnet only' >/dev/null
ufw allow 41641/udp comment 'Tailscale direct connections' >/dev/null
ufw --force enable >/dev/null
# any rule opening 22 to the world (an image default) is removed
while grep -qE '\] (22|22/tcp|OpenSSH) +ALLOW IN +Anywhere( \(v6\))?$' < <(ufw status numbered); do
  n=$(ufw status numbered | grep -E '\] (22|22/tcp|OpenSSH) +ALLOW IN +Anywhere( \(v6\))?$' | head -1 | sed -E 's/^\[ *([0-9]+)\].*/\1/')
  ufw --force delete "$n" >/dev/null
done

# ── 7. the stack's folder and the nightly backup ──────────────────────────────────────────────────────────
log "$RENE_ROOT"
install -d -m 750 -o deployer -g deployer "$RENE_ROOT" "$RENE_ROOT/releases" "$RENE_ROOT/shared"
install -d -m 700 -o deployer -g deployer "$RENE_ROOT/shared/authelia" "$RENE_ROOT/shared/authelia/secrets" \
  "$RENE_ROOT/shared/backups"

put_file /etc/systemd/system/rene-backup.service 0644 <<EOF || true
[Unit]
Description=René: nightly backup (both databases, volumes incl. silo, off-server copy)
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
User=deployer
ExecStart=/bin/bash $RENE_ROOT/current/infra/prod/backup.sh daily
EOF
put_file /etc/systemd/system/rene-backup.timer 0644 <<'EOF' || true
[Unit]
Description=René: nightly backup at 03:30

[Timer]
OnCalendar=*-*-* 03:30:00
RandomizedDelaySec=10m
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now rene-backup.timer >/dev/null

log "done; changed: ${CHANGED[*]:-nothing}"
docker --version
docker compose version
swapon --show
ufw status verbose | sed -n '1,20p'
