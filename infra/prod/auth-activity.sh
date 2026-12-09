#!/usr/bin/env bash
# Who signed in to the beta, and when: Authelia's own record of every sign-in attempt (its `authentication_logs`
# table, in the authelia-data volume), read on the server. René's Activity page records what people change, with
# their name; the sign-ins themselves stay with the gate, so this is where they are read.
#
#   make auth-activity HOST=<ssh-alias> [DAYS=7] [WHO=<username>] [LIMIT=50]
#   ssh <alias> 'bash -s -- 7 "" 50' < infra/prod/auth-activity.sh      (what the target runs)
#
# Runs as `deployer` (docker group): a throwaway container of René's own API image (Python, already on the server,
# nothing pulled) opens the SQLite file read-only through the running Authelia container's volume. Prints a summary per
# person (first and last successful sign-in, failures) and the latest attempts, newest first. Nothing is written,
# nothing leaves the server but this report (it holds usernames and IP addresses: read it, do not paste it anywhere).
set -euo pipefail

DAYS=${1:-7}
WHO=${2:-}
LIMIT=${3:-50}
PROJECT=po-copilot # `name:` in docker-compose.yml

[[ $DAYS =~ ^[0-9]+$ && $LIMIT =~ ^[0-9]+$ ]] || { echo "DAYS and LIMIT are whole numbers" >&2; exit 2; }
[[ -z $WHO || $WHO =~ ^[A-Za-z0-9._@-]+$ ]] || { echo "WHO is a username (letters, digits, . _ @ -)" >&2; exit 2; }

container() { # <service>: the running container of that service in René's stack
  docker ps -q --filter "label=com.docker.compose.project=$PROJECT" --filter "label=com.docker.compose.service=$1" | head -1
}
authelia=$(container authelia)
api=$(container copilot-api)
[[ -n $authelia ]] || { echo "Authelia is not running (docker compose ps)" >&2; exit 1; }
[[ -n $api ]] || { echo "copilot-api is not running: its image reads the file (docker compose ps)" >&2; exit 1; }
image=$(docker inspect --format '{{.Config.Image}}' "$api")

docker run --rm -i --network none --volumes-from "$authelia" --entrypoint python \
  -e DAYS="$DAYS" -e WHO="$WHO" -e LIMIT="$LIMIT" "$image" - <<'PY'
import os
import sqlite3
from datetime import datetime, timedelta, timezone

days, who, limit = int(os.environ["DAYS"]), os.environ["WHO"], int(os.environ["LIMIT"])
since = datetime.now(timezone.utc) - timedelta(days=days)
db = sqlite3.connect(f"file:{os.environ.get('AUTHELIA_DB', '/data/db.sqlite3')}?mode=ro", uri=True)  # read-only: Authelia keeps writing it
where, args = "time >= ?", [since.strftime("%Y-%m-%d %H:%M:%S")]
if who:
    where, args = where + " AND username = ?", args + [who]


def when(raw):
    """Authelia stores UTC; shown in UTC, to the second."""
    return str(raw)[:19].replace("T", " ") + " UTC"


print(f"Sign-ins on the beta, last {days} day(s){f', {who} only' if who else ''} (Authelia's record, UTC)\n")
rows = db.execute(
    f"""SELECT username, SUM(successful), SUM(NOT successful), MIN(CASE WHEN successful THEN time END),
               MAX(CASE WHEN successful THEN time END), MAX(time)
        FROM authentication_logs WHERE {where} GROUP BY username ORDER BY MAX(time) DESC""",
    args,
).fetchall()
if not rows:
    print("No sign-in attempt in this window.")
else:
    print(f"{'who':<22}{'ok':>5}{'failed':>8}   {'first ok':<24}{'last ok':<24}")
    for user, ok, failed, first, last, _ in rows:
        print(f"{user:<22}{ok:>5}{failed:>8}   {when(first) if first else '-':<24}{when(last) if last else '-':<24}")
    print(f"\nLatest {limit} attempts, newest first")
    print(f"{'when':<24}{'who':<22}{'result':<9}{'factor':<8}{'from':<18}")
    for t, user, ok, factor, ip in db.execute(
        f"""SELECT time, username, successful, auth_type, remote_ip FROM authentication_logs
            WHERE {where} ORDER BY time DESC LIMIT ?""",
        args + [limit],
    ):
        print(f"{when(t):<24}{user:<22}{'ok' if ok else 'FAILED':<9}{factor:<8}{ip or '-':<18}")
PY
