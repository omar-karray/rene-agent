#!/usr/bin/env bash
# Create .env from .env.example (if missing) and replace every `<generated>` value with a random secret.
# Idempotent: existing values are never overwritten.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "created .env from .env.example"
fi

# Append keys added to .env.example since .env was created (values never overwritten).
added=0
while IFS= read -r line; do
  [[ "$line" =~ ^([A-Z0-9_]+)= ]] || continue
  key="${BASH_REMATCH[1]}"
  # The local provider's keys were named after LM Studio (ADR-078): a .env that still uses LMSTUDIO_<x> keeps it
  # and does not get LOCAL_LLM_<x> beside it (two names for one value, and the new one would win).
  legacy="${key/#LOCAL_LLM_/LMSTUDIO_}"
  if [[ "$legacy" != "$key" ]] && grep -q "^${legacy}=" .env; then
    continue
  fi
  if ! grep -q "^${key}=" .env; then
    echo "$line" >> .env
    added=$((added + 1))
  fi
done < .env.example
[[ $added -gt 0 ]] && echo "added ${added} new key(s) from .env.example"

count=0
while grep -q '=<generated>$' .env; do
  key=$(grep -m1 '=<generated>$' .env | cut -d= -f1)
  secret=$(openssl rand -hex 32)
  # portable in-place edit (BSD and GNU sed)
  sed -i.bak "s|^${key}=<generated>$|${key}=${secret}|" .env && rm -f .env.bak
  count=$((count + 1))
done
echo "generated ${count} secret(s)"

# Passwords a person types (René's sign-in, ADR-122): 20 characters, not 64
passwords=0
while grep -q '=<generated-password>$' .env; do
  key=$(grep -m1 '=<generated-password>$' .env | cut -d= -f1)
  secret=$(openssl rand -hex 10)
  sed -i.bak "s|^${key}=<generated-password>$|${key}=${secret}|" .env && rm -f .env.bak
  passwords=$((passwords + 1))
done
[[ $passwords -gt 0 ]] && echo "generated ${passwords} sign-in password(s)"
# never printed: where to read them
echo "René's sign-in (http://copilot.localhost): AUTH_ADMIN_USERNAME / AUTH_ADMIN_PASSWORD and" \
  "AUTH_REVIEWER_USERNAME / AUTH_REVIEWER_PASSWORD in .env (accounts created by \`make migrate\`)"

# PLANE_API_KEY / PLANE_WEBHOOK_SECRET are filled by `make bootstrap`; DEMO_NOW empty means the real clock;
# EMBEDDINGS_URL / EMBEDDINGS_API_KEY empty mean the self-hosted LLM's server and key (ADR-078).
missing=$(grep -E '^[A-Z0-9_]+=$' .env \
  | grep -vE '^(DEMO_NOW|PLANE_API_KEY|PLANE_WEBHOOK_SECRET|EMBEDDINGS_URL|EMBEDDINGS_API_KEY)=' \
  | cut -d= -f1 | tr '\n' ' ' || true)
[[ -n "$missing" ]] && echo "still empty (filled by a human, see docs/PLAN.md §7): $missing"
exit 0
