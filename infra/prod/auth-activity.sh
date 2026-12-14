#!/usr/bin/env bash
# Who signed in to the beta, and when: René's own record of every sign-in attempt (the `auth_attempt` table, ADR-122),
# read on the server. René's Activity page records what people change, with their name; the sign-ins themselves stay
# with the gate, so this is where they are read.
#
#   make auth-activity HOST=<ssh-alias> [DAYS=7] [WHO=<username>] [LIMIT=50]
#   ssh <alias> 'bash -s -- 7 "" 50' < infra/prod/auth-activity.sh      (what the target runs)
#
# Runs as `deployer` (docker group): psql inside the running Postgres container, in a read-only transaction. Prints a
# summary per person (successful and failed sign-ins, first and last successful one) and the latest attempts, newest
# first. Nothing is written, nothing leaves the server but this report (it holds usernames and IP addresses: read it,
# do not paste it anywhere). Outcomes: ok, invalid (wrong password, unknown or disabled name). A name no account has is
# shown as <unknown> (what was typed is never stored); a locked or throttled refusal is not recorded (since the
# security review of 2026-12-12: the lock shows as five `invalid` in a row; rows written before may say locked or
# throttled).
set -euo pipefail

DAYS=${1:-7}
WHO=${2:-}
LIMIT=${3:-50}
PROJECT=po-copilot # `name:` in docker-compose.yml

[[ $DAYS =~ ^[0-9]+$ && $LIMIT =~ ^[0-9]+$ ]] || { echo "DAYS and LIMIT are whole numbers" >&2; exit 2; }
[[ -z $WHO || $WHO == "<unknown>" || $WHO =~ ^[A-Za-z0-9._@-]+$ ]] \
  || { echo "WHO is a username (letters, digits, . _ @ -) or <unknown>" >&2; exit 2; }

postgres=$(docker ps -q --filter "label=com.docker.compose.project=$PROJECT" \
  --filter "label=com.docker.compose.service=postgres" | head -1)
[[ -n $postgres ]] || { echo "Postgres is not running (docker compose ps)" >&2; exit 1; }

# A server still on a release before René's own sign-in (ADR-122, migration 0035) has no `auth_attempt`: Authelia
# guards it and keeps the sign-ins in its log. Say so instead of a SQL error; the deploy that brings 0035 creates it.
# shellcheck disable=SC2016 # expanded by the container's shell (the image's own variables)
# No `-i`, and stdin closed: this script arrives on ssh's stdin (`bash -s`), and an exec reading it would swallow
# the rest of the script, which would then end silently.
has_table=$(docker exec "$postgres" sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -X -q -At -c "select to_regclass('"'"'public.auth_attempt'"'"') is not null"' \
  </dev/null)
if [[ $has_table != t ]]; then
  echo "This server's René has no sign-in record of his own yet: it runs a release from before his own sign-in"
  echo "(ADR-122, migration 0035). Authelia guards it, and its log holds the sign-ins: docker compose logs authelia,"
  echo "in the stack's folder on the server. The next deploy migrates and creates the record."
  exit 0
fi

echo "Sign-ins on the beta, last $DAYS day(s)${WHO:+, $WHO only} (René's record, UTC)"
# the values travel as psql variables (checked above; `:'who'` quoted by psql), never spliced by the shell
# shellcheck disable=SC2016 # expanded by the container's shell (the image's own variables)
docker exec -i -e DAYS="$DAYS" -e WHO="$WHO" -e LIMIT="$LIMIT" "$postgres" sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -X -q -v ON_ERROR_STOP=1 \
     -v days="$DAYS" -v who="$WHO" -v lim="$LIMIT" -P footer=off' <<'SQL'
SET TIME ZONE 'UTC';
BEGIN READ ONLY;
\echo
WITH picked AS (
  SELECT at, username, outcome, address FROM auth_attempt
  WHERE at >= now() - make_interval(days => :days) AND (:'who' = '' OR username = :'who'))
SELECT username AS who,
       count(*) FILTER (WHERE outcome = 'ok') AS ok,
       count(*) FILTER (WHERE outcome <> 'ok') AS refused,
       to_char(min(at) FILTER (WHERE outcome = 'ok'), 'YYYY-MM-DD HH24:MI:SS') AS first_ok,
       to_char(max(at) FILTER (WHERE outcome = 'ok'), 'YYYY-MM-DD HH24:MI:SS') AS last_ok
FROM picked GROUP BY username ORDER BY max(at) DESC;
\echo Latest attempts, newest first
WITH picked AS (
  SELECT at, username, outcome, address FROM auth_attempt
  WHERE at >= now() - make_interval(days => :days) AND (:'who' = '' OR username = :'who'))
SELECT to_char(at, 'YYYY-MM-DD HH24:MI:SS') AS "when", username AS who, outcome,
       coalesce(nullif(address, ''), '-') AS "from"
FROM picked ORDER BY at DESC LIMIT :lim;
ROLLBACK;
SQL
