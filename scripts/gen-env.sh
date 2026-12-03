#!/usr/bin/env bash
# Create .env from .env.example (if missing) and replace every `<generated>` value with a random secret.
# Idempotent: existing values are never overwritten.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "created .env from .env.example"
fi

count=0
while grep -q '=<generated>$' .env; do
  key=$(grep -m1 '=<generated>$' .env | cut -d= -f1)
  secret=$(openssl rand -hex 32)
  # portable in-place edit (BSD and GNU sed)
  sed -i.bak "s|^${key}=<generated>$|${key}=${secret}|" .env && rm -f .env.bak
  count=$((count + 1))
done
echo "generated ${count} secret(s)"

missing=$(grep -E '^[A-Z0-9_]+=$' .env | grep -v '^DEMO_NOW=' | cut -d= -f1 | tr '\n' ' ' || true)
[[ -n "$missing" ]] && echo "still empty (filled by a human, see docs/PLAN.md §7): $missing"
exit 0
