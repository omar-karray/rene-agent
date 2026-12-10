# Production runbook: René on the Hetzner server

**Internal, never published** (rule 14): no page of the docs site links here or copies it. It names files, not
hosts: the server's address, its tailnet name and the model server's never appear in the repo. The parent name
`rene.is-a.dev` is public by nature (is-a.dev's register).

Prepared in the repo on 2026-12-07 (ADR-071). **Nothing below has been run.** Every step that touches the server,
DNS, is-a.dev, Cloudflare, Tailscale, GitHub's settings or a registry is marked **« needs the owner's go »**.

| File | What it is |
|---|---|
| `infra/prod/compose.prod.yml` | the production overlay on `docker-compose.yml` |
| `infra/prod/env.prod.example` | the production keys of the server's `.env` (placeholders) |
| `infra/prod/traefik/dynamic.yml` | Traefik's middlewares: strip `Remote-*`, the gate, HSTS |
| `infra/prod/authelia/configuration.yml`, `users.example.yml` | the sign-in: rules, session, users file's shape |
| `infra/prod/bootstrap.sh` | the server's base set-up, once, as root |
| `infra/prod/deploy.sh`, `lib.sh` | activate a release, roll back, status (as `deployer`) |
| `infra/prod/backup.sh`, `restore.sh` | backups, restore, restore test, the golden demo state |
| `infra/prod/is-a-dev/` | the register files (set-up A) and the NS justification (set-up B) |
| `.circleci/config.yml` | CircleCI: the checks on every push (offline), then on `main` the deploy (`release.sh offline` from an ARM machine on the tailnet) and a rollback by hand (ADR-105) |
| `api/tests/platform/test_prod_gate.py` | the gate's trust boundary, tested on these files (`make test`) |

---

## 1. The shape, in one screen

```
 internet ──80/443──▶ Traefik ──(strip Remote-*)──▶ Authelia forward-auth ──▶ René web / API, Plane, Mailpit
                        │                                                     │
                        └─ 127.0.0.1:8081 « ops » (server shell only)          ├─ Postgres (pgvector) ─┐ on the
                                                                              ├─ Plane's Postgres 15 ─┘ server
 tailnet ──22──▶ sshd (deployer, keys)       copilot-api ──tailnet──▶ model server (`local` provider)
 silo (private, no port): René's files, Plane's uploads             Mistral API (`mistral`, pseudonymised)
 backups ──rclone, encrypted──▶ R2 bucket used only as a backup target
```

- **Edge:** Traefik is the only thing listening on the internet: 80 answers Let's Encrypt's HTTP challenge and
  redirects to 443. Certificates per name (set-up A). The `*.localhost` routers of the local stack move to a
  loopback entry point, `ops` (`127.0.0.1:8081` on the server), used by the scripts and through an SSH tunnel.
- **One login:** Authelia, forward-auth on **every** public router (applied at the entry point, so no router can
  forget it), session cookie on the parent name.
- **Images:** built for `linux/arm64` (the server is a Hetzner CAX, ARM64), named with the commit sha, by
  CircleCI's ARM machine or from a Mac (`make release`, §12), and loaded on the server over SSH (no registry
  needed; a push to GHCR stays possible with `STEP=all`). Never built on the server.
- **Storage:** silo, as locally, for our files and Plane's uploads (owner, 2026-12-07); private, no published
  port. Backups go off the server, encrypted, to an R2 bucket used only as a backup target (§10).
- **Databases stay on the server** (§3). The model server is the only service outside the stack.

## 2. Decisions (ADR-071) and why

| Decision | Why | Weighed |
|---|---|---|
| Authelia + Traefik forward-auth | one container, users in a file, sessions on the parent domain, logout, optional TOTP; plugs into the edge we have | Authentik (Postgres + Redis + worker for four people), Keycloak (heavier), basic auth (no session, no logout), oauth2-proxy (needs an outside identity provider) |
| Set-up A (A + CNAME records, Let's Encrypt HTTP challenge) first | works today without anyone's approval | set-up B (own Cloudflare zone, needs NS from is-a.dev): asked for, adopted if granted |
| Images built in CI, pulled by tag | the server has 2 vCPU and no memory to spare for builds; a tag is a rollback | building on the server |
| Strip `Remote-*` at the entry point | the API records `Remote-User` as the person: only the gate may set it | per-router middlewares (one forgotten router = forged names) |
| silo for files (owner, 2026-12-07) | Plane's browser uploads need a presigned POST, which R2 lacks; the 8 GB server has room (~100 MB); same store as locally | Cloudflare R2 for both (chosen, then dropped the same day: §9) |
| Off-server backups: encrypted rclone copy to an R2 bucket | another provider than the server's; plain uploads (no presigned POST needed); bucket lock makes copies undeletable for 7 days; nearly free at this size | Hetzner Storage Box (same provider as the server; fine too, §10) |
| Postgres on the server | §3 | Postgres on the model server |
| 8 GB server (target; created by the owner on 2026-12-07) | §4 | staying on 4 GB |

## 3. Why Postgres stays on the server (owner, 2026-12-07)

Both databases (ours with pgvector, Plane's) run next to the apps; the model server keeps only the model.

- **Latency of many short queries.** A page of René, a graph run or a Plane request makes tens to hundreds of
  small queries in sequence. On the same host each costs well under a millisecond; over the tailnet (WireGuard to
  a home connection) each costs a round trip of milliseconds, multiplied by every query: pages and runs would slow
  by seconds.
- **The whole stack would depend on a home machine.** Today, if the model server is off, René still serves
  (health shows the model « down »; reading, the backlog, Plane and the console work). With the databases there,
  a home power cut, a router reboot or the Mac's sleep takes down everything, Plane included.
- **ADR-056's run locks on a WAN link.** Each run holds a session-level advisory lock on its own connection; a
  network blip drops the connection, releases the lock, and a healthy run looks dead to the sweep. On the same
  host that does not happen.
- **Backups at home.** The dumps, the restore and the demo reset would run against a machine on a residential line
  and depend on it being up at 03:30.
- The model server is reached for what needs it (chat, reading, embeddings), each call long enough that the
  tailnet's round trip does not matter.

## 4. Memory: the plan to rent

Measured on the local stack at rest (2026-12-07, `docker stats`, PRODUCTION_NOTES): **≈ 2.0 GiB over 17
containers**; Plane's worker alone 715 MiB; plane-api, copilot-api, plane-live, plane-beat and RabbitMQ 140–170 MiB
each. The first server checked had **3.7 GiB of RAM, no swap**, 2 vCPU: the analysis below is why the
production server is **8 GB** (created by the owner on 2026-12-07, on the tailnet; the limits are sized for it).

The limits set in `compose.prod.yml` (a cap per container, not a reservation: a container over its cap is killed
and restarted by its policy):

| Service | At rest (measured or estimate) | Limit |
|---|---|---|
| plane-worker | 715 MiB measured | 1 GiB |
| copilot-api | ~160 MiB measured | 1 GiB (2 GiB if `EMBEDDINGS_BACKEND=local`) |
| postgres (pgvector) | ~100 MiB est. | 768 MiB |
| plane-api | ~160 MiB measured | 512 MiB |
| plane-mq (RabbitMQ) | ~150 MiB measured | 512 MiB (it throttles at 40 % of its limit) |
| plane-db | ~60 MiB est. | 384 MiB |
| copilot-web | ~80 MiB est. | 384 MiB |
| plane-live, plane-beat | ~150 MiB measured each | 256 MiB each |
| plane-space | ~80 MiB est. | 256 MiB |
| authelia | ~30 MiB est. (argon2: 64 MiB per sign-in) | 256 MiB |
| silo | ~100 MiB measured (T0.2) | 384 MiB |
| traefik | ~50 MiB est. | 192 MiB |
| mailpit, plane-redis, plane-web, plane-admin, plane-proxy | 10–40 MiB est. each | 128 MiB each |
| plane-migrator, silo-init (one-shots at start) | ~200 MiB, ~10 MiB est. | 512 MiB, 64 MiB |
| **Total of the limits, long-running** | | **6.7 GiB** (6 848 MiB) |

**What fits in 4 GB (3.7 GiB usable):** the stack at rest (≈ 2.0 GiB, silo included, + Authelia) plus the system
(kernel, dockerd, containerd, tailscaled: ≈ 0.4–0.5 GiB) ≈ **2.4 GiB**. That leaves ≈ 1.3 GiB for everything that
moves: an analysis run (copilot-api and Postgres grow by several hundred MiB), Plane's worker spikes, the nightly
`pg_dump`, a deploy (the migration container runs beside the old API), a demo reset (every writer restarted). One of
these at a time fits; two at once (a reviewer's run during the backup, a deploy during a demo) reach the limit and
swap. **What does not fit in 4 GB:** BookStack (+ its database, ≈ 0.3 GiB) and Prefect (server + worker,
≈ 0.5 GiB) when they land; the in-process embeddings fallback (≈ 1.5 GiB); building images on the server.

**Target: 8 GB (the server the owner created).** The limits (6.7 GiB) fit in RAM with the system (≈ 0.5 GiB):
≈ 7.2 GiB if every container sat at its cap at once, of ≈ 7.6 GiB usable; at rest ≈ 2.1 GiB, so ≈ 5 GiB free;
swap (4 GiB) stays a safety net instead of working memory, and BookStack and Prefect have room when they land.
Check after the bootstrap: `free -h` shows ≈ 7.5 GiB total and the 4 GiB swap.

## 5. The trust boundary: who is `Remote-User`

`current_user` (`api/app/activity/scope.py`) records the `Remote-User` header with every action
(`activity_event.username`, runs, chat threads, change log). Only the gate may set it:

1. **Traefik strips** `Remote-User`, `Remote-Groups`, `Remote-Name`, `Remote-Email` from every request on both
   entry points (`remote-strip`, first in the chain, applied to the entry point itself).
2. **Authelia sets them** (forward-auth `authResponseHeaders`) for a signed-in person. On a bypassed route
   (§7) it sets none: the request reaches the app as `local`, never as someone else.
3. **The API refuses ambiguity:** two `Remote-User` headers, or one with a comma, means something let a client's
   header through: 400, never a guess. A look-alike (`Remote_User`, `X-Remote-User`) is ignored. The account menu's
   `GET /me` (`api/app/activity/me.py`) also reads `Remote-Name`, `Remote-Email` and `Remote-Groups`, the same way
   (raw headers, not in the OpenAPI schema): any of them sent twice is a 400, so is a comma in `Remote-Email`
   (a display name may hold one; the groups are comma-separated). Without `Remote-User` the others are ignored.
   The four names are one list: stripped, forwarded by the gate, read by the API (checked by the test below).
4. **Inside the stack's networks** the header is not checked: Plane's webhooks and the health checks come from
   there. Nothing publishes a port but Traefik (Docker's published ports bypass ufw: the overlay's port list is the
   containers' firewall).

`make test` checks all of it on the files themselves (`api/tests/platform/test_prod_gate.py`): the middleware order, the
stripped headers, no router on port 80 or on all entry points, only Traefik publishing, Authelia's open routes,
health check + restart + memory limit on every service, no IP or hash in `infra/prod/`.

## 6. First deploy, step by step

Order matters: the server first, then names, then the stack. Each step says how to check it.

1. **The server** exists: a Hetzner **CAX21** (Ampere Altra, **ARM64**, 4 vCPU, 8 GB), in Nuremberg, Ubuntu, on the
   tailnet (the owner, 2026-12-07; facts confirmed 2026-12-09; written `<SERVER>` here, its name and address never in
   the repo). ARM64 decides the images' platform: `linux/arm64`, built natively on GitHub's ARM runner or on a Mac
   with Apple silicon, never under emulation. It has only `root`, and Tailscale SSH refuses a local user that does not exist:
   the first way in is **root over Tailscale SSH** (`ssh root@<SERVER>`), with Tailscale's browser check.
   `deployer` exists only after step 2.
2. **Base set-up.** **« needs the owner's go »** As root over Tailscale SSH (step 1): copy
   `infra/prod/bootstrap.sh` and the deployer's public key, then
   `DEPLOYER_PUBKEY_FILE=/root/deployer.pub bash bootstrap.sh`. Generate the key pair on the owner's machine
   (`ssh-keygen -t ed25519 -f deployer -C deployer`); the private half goes only to GitHub's secret (step 10).
   Check: the summary it prints (docker, compose, swap, ufw: 80/443 anywhere, 22 on the tailnet only);
   a second run prints `changed: nothing`.
3. **Hetzner cloud firewall** (if one is attached): the same rules (80/443 in, nothing else), or none (ufw does it).
   **« needs the owner's go »**
4. **Tailscale ACL for CI:** an OAuth client that may create `tag:ci` keys (ephemeral), and a rule letting
   `tag:ci` reach the server on port 22 only, as `deployer` (Tailscale SSH answers the tailnet's port 22: the
   policy's `accept` rule is the access; the deploy key is kept for an sshd path). **« needs the owner's go »**
5. **The off-server backup target:** one Cloudflare R2 bucket used only for backups (private, no public access, no
   `r2.dev` URL, location EU if wanted), one API token with Object Read & Write on that bucket only, its lifecycle
   and lock rules (§10). The live files stay on silo on the server: nothing to set up for them. **« needs the
   owner's go »**
6. **The server's `.env`** (as `deployer`, in `/srv/rene/shared/.env`, mode 600): in a scratch folder with this
   repo, `./scripts/gen-env.sh` (generates every `<generated>` secret), then add the keys of
   `infra/prod/env.prod.example`, changing in place the keys both files have. Fill: `PUBLIC_DOMAIN=rene.is-a.dev`,
   `ACME_EMAIL`, `RENE_REGISTRY`, the `BACKUP_*` keys (§10), `LOCAL_LLM_URL` (the model server's
   Tailscale IPv4, `tailscale ip -4 <its name>`, not its name: the containers do not resolve tailnet names, short
   or full, since Docker gives them its own resolver; the model server listens on its localhost and is published to
   the tailnet only, by `tailscale serve --bg --tcp 1234 tcp://127.0.0.1:1234` on that machine; a `.env` written
   before ADR-078 holds `LMSTUDIO_URL`, still read: keep one of the two), `MISTRAL_API_KEY`
   if used, `DEMO_NOW` as the demo needs. Keep `ACME_CA_SERVER` on staging for now.
   **« needs the owner's go »** (secrets)
7. **Authelia's files:** three secrets, `openssl rand -hex 64` each, in
   `/srv/rene/shared/authelia/secrets/{session_secret,storage_encryption_key,reset_password_jwt_secret}` (600);
   the users file `/srv/rene/shared/authelia/users.yml` (600) in the shape of `users.example.yml`, one entry per
   person (§8). **« needs the owner's go »** (names and passwords)
8. **DNS (set-up A):** fill `infra/prod/is-a-dev/*.json` (`<GITHUB_USERNAME>`, `<SERVER_IPV4>`) and open the
   pull request(s) on `is-a-dev/register`; with it, or later, the NS request (set-up B, text in
   `infra/prod/is-a-dev/README.md`). Check, once merged: `dig +short app.rene.is-a.dev` returns the server's IP.
   **« needs the owner's go »**
9. **Registry access from the server:** GHCR packages are private by default. Either make the two packages public
   (they hold no secret: the code is the repo's), or as `deployer`:
   `docker login ghcr.io -u <owner> --password-stdin` with a token limited to `read:packages`.
   **« needs the owner's go »**
10. **CircleCI:** the project on the repo (GitHub app, trigger « all pushes », config `.circleci/config.yml`) and a
    context `production` holding `TS_OAUTH_SECRET`, `DEPLOY_HOST`, `DEPLOY_SSH_KEY` (CircleCI's own key, its
    public half in deployer's `authorized_keys`), `DEPLOY_KNOWN_HOSTS` (the host key Tailscale publishes for the
    server, keyed by `DEPLOY_HOST`, checked against `tailscale status`).
    **« needs the owner's go »**
11. **First run of CD:** a push to `main` (CircleCI). It builds and loads the two images, sends the release
    and runs `deploy.sh activate <sha>`: pull, migrate (first time: no backup, nothing to roll back to), start,
    health (Let's Encrypt **staging** certificates: the public check runs with `--insecure`). **« needs the
    owner's go »** Check: `deploy.sh status`, every service healthy.
12. **Plane's own set-up** (once, on the server, as `deployer` in `/srv/rene/current`): `python3
    scripts/bootstrap.py --plane-only` (instance admin, workspace, API key and webhook written into the shared
    `.env`: `.env` in the release is a link to it), then `docker compose up -d copilot-api` so the API reads them.
    The edge checks of `make bootstrap` are skipped: they use the local names.
13. **Data:** `docker compose exec copilot-api python -m app.db.migrate` (already done by the deploy),
    `docker compose exec copilot-api python -m app.seed.load` (the Cadenza dataset into accounts, silo, Mailpit and
    Plane), then the pipeline from the console (Runs: reset, analysis, prioritize) or the make targets' commands.
    **« needs the owner's go »** (it calls the model server)
14. **Production certificates:** comment out `ACME_CA_SERVER` in the shared `.env`, then drop the staging
    certificates with their volume: `docker compose rm -sf traefik && docker volume rm po-copilot_traefik-acme &&
    docker compose up -d traefik`. Check in a browser: a valid certificate on every name. **« needs the owner's go »**
15. **The golden demo state:** `bash infra/prod/backup.sh golden` once the demo data is right (§11).
16. **After-deploy checks** (§13), then hand the reviewers their accounts.

## 7. Routes that stay open

| Route | Why | Protection |
|---|---|---|
| `auth.<domain>` | Authelia's sign-in portal | Authelia's regulation (5 failures in 10 min: banned 15 min) |
| `<domain>` (parent) | redirects to `app.` only | serves nothing |
| `app.<domain>` `GET /api/health/live` | an uptime probe | answers « alive », no data, no person |
| port 80 | Let's Encrypt's HTTP challenge + redirect to 443 | Traefik answers the challenge itself |

Not routes, so nothing to open: Plane's webhooks to René (plane-worker → `copilot-api:8000`, internal), Mailpit's
SMTP (internal), Docker's health checks, the `ops` entry point (loopback). Everything else: `default_policy: deny`,
then groups (`admins` everywhere; `reviewers` on app, plane, mail; the Traefik dashboard is admins only).

## 8. Accounts

### Adding a reviewer

1. On the server: `docker compose run --rm --no-deps authelia authelia crypto hash generate argon2` (it prompts
   for the password: never on the command line, never in the shell history).
2. Add the entry to `/srv/rene/shared/authelia/users.yml`: the key is the username (what René's trace shows: at
   most 64 characters, no comma), `displayname`, `password` (the digest, quoted), `email` (any address of theirs, or
   `<name>@example.invalid`: no mail is sent), `groups: [reviewers]`. Authelia watches the file: no restart.
3. Hand the password over out of band (not by e-mail in clear). Removing someone: `disabled: true` (their trace
   stays readable under their name), or delete the entry.
4. Optional, per person: TOTP. They register it from the portal; the one-time code to confirm is written to
   `docker compose exec authelia cat /data/notification.txt` (no mail flow). Then raise the rule to `two_factor`.

### What a reviewer can and cannot do (ADR-107)

The console is read-only for `reviewers`; `admins` act everywhere. **Enforced by the API**, not only by the web:
the console's buttons are greyed from `GET /api/me`'s `can_act`, and a request sent by hand gets the same
`403 read-only account: console actions are for admins`. The rule (`api/app/activity/roles.py`): no
`Remote-User` (the local stack, the tests, the stack's own network) → every right; behind the gate, only the
group `admins` acts; a person in no group, or in another group, reads (it fails closed).

| A reviewer can | A reviewer cannot (403) |
|---|---|
| read every console page: runs, traces, prompts, evals, bench sessions and scores, checks' last reports, models, providers, knowledge status, activity | launch an ingest, analysis, knowledge rebuild, seed or reset/restore (`/ingest/run`, `/analysis/run`, `/console/knowledge/run`, `/console/seed/run`, `/console/reset`) |
| ask René in the chat (the app's and the console's assistant page), with the model of their choice for their turns | generate a dataset or a question set, import, edit, resolve or duplicate a set (`/console/generate…`, `/console/question-sets…`) |
| run the checks that only read: connectors, knowledge, privacy | create, launch, stop, judge or annotate a bench session (`/console/bench/…`); launch or stop a step eval (`/console/evals/runs…`) |
| test a provider's connection (`/console/providers/{p}/check`: a health request, nothing written) | change a graph's model, the storage backend, or run the model, storage and database checks (they write or call a model) |
| use the product's screens as a PO (see below) | inject a simulated signal (`/simulate/inject`) |

**Not restricted (the owner decides later):** the product's own writes stay open to reviewers: the stories'
approval and push to Plane, drafts, renames, René's proposals and their decisions, undo, the guided analysis,
the Priorisation re-run (`/prioritize/run`, also greyed on the console), the what-if, « Expliquer », the weekly
digest. The full list, each with its reason, is `OPEN` in `api/tests/console/test_read_only.py`: that test
walks every route of the API and fails on any write that is neither guarded nor listed there.

To make someone an admin: add `admins` to their `groups` in the users file (Authelia watches it: no restart;
their next request carries the group).

### Plane's own accounts (Plane is not changed)

Plane v1.5.1 Community keeps its own users. Its sign-in options are set in god-mode (`plane.<domain>/god-mode`,
Authentication): email + password or magic code, and Google / GitHub / GitLab OAuth; OIDC and SAML belong to
Plane's paid editions as far as its docs say (**to confirm on the running instance's god-mode page**). So Authelia
cannot sign a person into Plane. The options:

| Option | What the reviewer does | Trace in Plane | Cost |
|---|---|---|---|
| **A. A Plane account each** (recommended) | signs in at the gate, then once into Plane (its session lasts) | each edit in Plane under their name | the admin invites them (the invite lands in Mailpit; they set a password) |
| B. One shared demo account | same, with a shared password | none per person in Plane | a shared secret |
| C. Plane through René only | never opens Plane (rule for `plane.` restricted to `admins`) | none needed | they see Plane's backlog only as René shows it |
| D. SSO into Plane | not possible on Community: Plane's OIDC/SAML are paid; Authelia can be an OIDC provider, but not a Google/GitHub/GitLab one | | an edition change: out of scope |

Whatever the option, René's writes to Plane go through one API key, and the trace of who approved a push is ours
(`activity_event`), not Plane's.

### The account menu (René's top bars)

The avatar at the right of both top bars (product and console) shows the signed-in person's initials; its menu,
their display name, e-mail and role (`admins` → « Administrateur », `reviewers` → « Relecteur », any other group →
« Membre »), a link to the settings screen and **Se déconnecter**. The web reads it all from `GET /api/me`, which
reads the gate's headers (§5). Locally (no gate) the menu says « Session locale » and offers no sign-out.

Two settings of `copilot-api`, both written in `compose.prod.yml` from `PUBLIC_DOMAIN` (no key in the server's
`.env`; empty or `*.localhost` locally):

| Setting | Production value | Used for |
|---|---|---|
| `AUTH_PUBLIC_URL` | `https://auth.${PUBLIC_DOMAIN}` | the sign-out link; empty = no sign-out shown |
| `WEB_PUBLIC_URL` | `https://app.${PUBLIC_DOMAIN}` | where the sign-out sends the browser back (and the weekly digest's links) |

The sign-out link is Authelia's portal page `/logout?rd=<WEB_PUBLIC_URL>/` (4.39: the portal route `/logout`,
query parameter `rd`). Authelia ends the session, then follows `rd` only if it is a « safe » target (https, inside
the session cookie's domain, which `app.<domain>` is); back on René, the gate asks for the sign-in again.

### The sign-in page

Authelia's portal wears René's mark through its own options only (no custom CSS, no configurable portal name):

- `theme: auto` (`infra/prod/authelia/configuration.yml`): light or dark as the system says, as René's own
  « Système » theme.
- `server.asset_path: /config/assets/`: Authelia serves `logo.png` and `favicon.ico` from there instead of its own.
  The files are in the repo, `infra/prod/authelia/assets/`, mounted read-only by `compose.prod.yml`.

**Changing the logo:** replace `infra/prod/authelia/assets/logo.png` (a transparent PNG, square; Authelia scales it,
256 px is plenty) and/or `favicon.ico` (16, 32 and 48 px), same file names, then deploy. The files are mounted
through `current/`; a deploy that leaves Authelia's compose definition unchanged may not recreate the container, so
after it: `docker compose up -d --force-recreate authelia` (sessions live in Authelia's memory: everyone signs in
again). The deploy that first adds the mount recreates it by itself. Today's files are René's mark
(`docs/site/public/favicon.svg`, the indigo « R ») rendered in IBM Plex Sans. `make test` checks the mount, the key
and that both files are a PNG and an icon (`api/tests/platform/test_prod_gate.py`).

## 9. Storage: silo (owner, 2026-12-07)

Production uses silo, as the local stack does (ADR-023), for both apps:

- **René:** the `s3` backend on `http://silo:9000`, bucket `S3_BUCKET` created at first start by `silo-init`. Our
  API never hands out a URL to a file: it reads the object and serves it itself, behind the gate.
- **Plane:** `USE_MINIO=1`, bucket `uploads` (Plane creates it at boot). Presigned URLs are built on the request's
  host, in https (`MINIO_ENDPOINT_SSL=1`), and live 15 min (`SIGNED_URL_EXPIRATION=900`): the browser uploads
  (presigned POST) and reads (presigned GET) through `https://plane.<domain>/uploads/…`, behind the gate, and
  plane-proxy forwards that path to silo. Attachments, editor images and avatars work.
- **Private:** silo publishes no port. Its S3 API is reached on the stack's networks only; its console only on
  the loopback `ops` entry point (`storage.localhost`, through an SSH tunnel), never on a public name. Its
  credentials are the named secrets `S3_ACCESS_KEY_ID` / `S3_SECRET_ACCESS_KEY` of the server's `.env`
  (generated).
- **Why not R2** (chosen in the morning, dropped the same day): R2 has no presigned POST (Cloudflare's docs:
  « POST (multipart form uploads via HTML forms) is not currently supported »), and Plane v1.5.1 uploads every
  browser file with `generate_presigned_post` (`plane/settings/storage.py`): on R2 those uploads fail. R2 also has
  no object versioning. The 8 GB server has room for silo (~100 MB), and the store is the one the local stack
  already runs and the demo snapshot already covers.
- **Its data** is the `silodata` volume: in the nightly backup (silo stopped for the copy, seconds), restored with
  the databases so Plane's attachments always match `plane-db`.

## 10. Backups and restore

**What, when, where.** `backup.sh daily` at 03:30 (systemd `rene-backup.timer`, as `deployer`): both databases
(`pg_dump -Fc`), the volumes (silo's objects, Mailpit, the `local` storage backend, Authelia's database), a manifest
(release, `DEMO_NOW`, images) and checksums, into `/srv/rene/shared/backups/daily/<time>/` (700). Silo and Mailpit
are stopped for their copy (seconds). Kept 7 days; Sunday's is also kept 4 weeks (`weekly/`, hard links).
`pre-deploy/<sha>` (databases only) before each migration, last 5 kept on this disk. Not backed up: Plane's valkey
(cache) and RabbitMQ (queue, purged on restore), certificates, the embedding model files, recorded LLM answers.

**Off the server (recommended target: a Cloudflare R2 bucket used only for backups).** Each daily and golden backup
folder is copied by rclone, **encrypted on the server** (rclone `crypt`: contents and names; the bucket only ever
holds ciphertext), to `offsite:<kind>/<label>`. Why R2 for this: another provider than the server's (a Hetzner
account or data-centre problem does not take the backups with it), plain uploads from rclone (no presigned POST
needed), bucket lock rules, nearly free at this size (well under R2's free 10 GB). A Hetzner Storage Box (SFTP,
rclone too) works the same way and is the choice if one provider is preferred. On the bucket:
- a **lifecycle rule**: delete objects under `daily/` after 30 days (the server's weekly backups point at dailies
  of the last 4 weeks); `golden/` kept;
- a **bucket lock rule**: objects under `daily/` and `golden/` cannot be deleted or overwritten for 7 days, so a
  leaked token or a bad script cannot erase last week's copies;
- both in the dashboard (bucket → Settings) or with wrangler (`wrangler r2 bucket lifecycle add …`,
  `wrangler r2 bucket lock add …`). **« needs the owner's go »**
- keys in `.env`: `BACKUP_R2_ENDPOINT`, `BACKUP_R2_BUCKET`, `BACKUP_R2_ACCESS_KEY_ID`,
  `BACKUP_R2_SECRET_ACCESS_KEY`, `BACKUP_CRYPT_PASSWORD`. **Keep a copy of the passphrase off the server** (the
  owner's password manager): without it the off-server copy is unreadable after losing the server.

A failed off-server copy keeps the local backup and makes the unit fail (`systemctl status rene-backup`); with the
keys empty, every run says « no off-server copy ».

**Restore** (as `deployer`, in `/srv/rene/current`):
```
bash infra/prod/restore.sh verify /srv/rene/shared/backups/daily/<time>   # first, always: touches nothing live
bash infra/prod/restore.sh full   /srv/rene/shared/backups/daily/<time>   # asks to type "restore"
```
`full` stops the writers (silo included), drops and recreates both databases and `pg_restore`s them, replaces the
volumes (silo's objects with them), flushes Plane's cache and purges its queue, starts everything and waits until
healthy, then prints the row counts. **From the off-server copy** (a new server, a lost disk): after the bootstrap
and a first deploy, `restore.sh fetch daily/<time>` downloads and decrypts it into `backups/daily/<time>/` and runs
`verify`; then `full` on it. If the backup was taken on another release, deploy that release first
(`deploy.sh rollback`, or a CircleCI rollback), or migrate after the restore.

**Test the restore** (monthly, and after any change to these scripts): `restore.sh verify` on the latest daily
restores both dumps into throwaway Postgres containers (the stack's own images, no network, removed after), checks
the checksums and the archives (silo: each bucket and its object count), and prints row counts: compare them with the live ones
(`docker compose exec postgres psql -U copilot -c "select count(*) from feedback"`). Once a month, also
`restore.sh fetch` of the latest daily: proves the off-server copy and the passphrase work. Once before the jury, a
real `full` restore of the latest daily on the running server, then the after-deploy checks (§13).

## 11. The demo state on the server (rule 13)

The local `make demo-bake` / `make demo-reset` (`scripts/demo_state.py`) reach the `*.localhost` names on
port 80, which on the server is public and redirects to HTTPS (those names live on the loopback `ops` entry point). Their server equivalent is the same backup and restore code, on a named backup:

- **bake:** `bash infra/prod/backup.sh golden [label]` → `backups/golden/<label>/` (never pruned; a previous bake
  is kept as `<label>.previous.<time>`), silo's objects included, copied off the server under `golden/`.
- **reset:** `bash infra/prod/restore.sh golden [label]`. Refused when `DEMO_NOW` differs from the bake's; refused
  when the release differs unless `--yes`. Then the full restore, the API's switches back to the `.env` defaults
  (replay, storage backend), the counts printed. Budget as locally: under 3 minutes (E2); measure it on the server.

## 12. Routine

- **Deploy:** merge a pull request into `main`: CircleCI runs the checks, then the `deploy` job (one at a time:
  a serial group). Watch: the job's `status` step, or `deploy.sh status` on the server.
- **Releasing from a machine** (CI down, or its build too slow): from a clean checkout of main on a Mac with
  Apple silicon (native `linux/arm64`), `make release STEP=offline RENE_REGISTRY=ghcr.io/<owner> HOST=<ssh-alias>`:
  `infra/prod/release.sh` builds both images tagged with HEAD's sha, loads them on the server over SSH, sends the
  repo at HEAD (`git archive`) and runs `deploy.sh activate`: what CircleCI's deploy job runs. With a GHCR login
  allowed to write packages, `STEP=all` pushes instead of loading; `STEP=images` only builds and pushes; `STEP=ship`
  only deploys images already on the server or pushed. `<ssh-alias>` is the person's SSH alias for `deployer` over the tailnet.
- **Rollback:** CircleCI → Trigger Pipeline on `main` with `action=rollback`, or on the server `bash /srv/rene/current/infra/prod/deploy.sh rollback`.
  It switches to the previous release (its images are still on the server). A failed health check after a deploy
  rolls back by itself. **Migrations are not reverted:** if the previous release cannot read the new schema (it
  fails its health check or errors on pages), restore `backups/pre-deploy/<sha>` with `restore.sh full`; data
  written since the deploy is lost, so decide with the owner.
- **Logs:** `docker compose logs -f --tail=100 <service>` in `/srv/rene/current` (rotated: 10 MB × 5 per
  container); Traefik's access log is in its logs; Authelia's sign-ins in `docker compose logs authelia`.
- **Updates:** security updates install by themselves, without reboot; when `/var/run/reboot-required` exists,
  reboot at a quiet time (the stack restarts by itself: `restart: unless-stopped`, Docker enabled).
  Image bumps (Plane, Postgres, Authelia, Traefik) go through a pull request and a deploy like code.
- **Reaching the console without the gate:** `ssh -L 8081:127.0.0.1:8081 deployer@<SERVER>` then
  `http://copilot.localhost:8081` (browsers resolve `*.localhost` to the loopback): acts as `local`.

## 13. After a deploy, check

- `deploy.sh status`: every service `healthy`, the expected tag current.
- In a private window: `https://app.rene.is-a.dev` sends to `auth.`; after sign-in, back to the app; the header
  shows the model; `/console` opens; `plane.` and `mail.` open without a second gate sign-in. The sign-in page
  shows René's « R » (logo and tab icon); after sign-in the avatar shows the person's initials, its menu their name,
  e-mail and role; « Se déconnecter » ends the session and lands back on the sign-in page.
- `https://app.rene.is-a.dev/api/health` (signed in): database ok, storage ok (silo), model server reachable over the
  tailnet, Plane ok.
- The trace: an action (rename, chat question) appears in the console's Activity page under the person's name.
- A spoof attempt is ignored: `curl -s -H 'Remote-User: someone' https://app.rene.is-a.dev/api/health/live` works
  (open route) and nothing is recorded under « someone ».
- Certificates valid (not staging) on every name; `http://` redirects to `https://`.
- `systemctl list-timers rene-backup.timer` shows the next run; after the first night, `restore.sh verify` on it.

## 14. Who did what

- **In René:** every action carries the signed-in person (`activity_event.username`; runs, chat threads, the change
  log beside `actor`): the console's Activity page lists it, filtered by person. On the server:
  `docker compose exec postgres psql -U copilot -c "select at, username, type, actor from activity_event order by at desc limit 50"`.
- **Sign-ins:** Authelia keeps every attempt in its SQLite (`authentication_logs`: when, who, ok or failed, factor,
  IP). From the Mac: `make auth-activity HOST=<ssh-alias> [DAYS=7] [WHO=<user>] [LIMIT=50]`
  (`infra/prod/auth-activity.sh`, read-only, run over SSH as `deployer`: a throwaway container of René's API image opens
  the file through Authelia's volume; a summary per person, then the latest attempts). Its log has them too.
- **Deploys and rollbacks:** `/srv/rene/shared/deploys.log` (when, who: `ci:<CircleCI user>` or the person,
  from → to, result), and the deploy job in CircleCI.
- **Server access:** Tailscale's admin log (who connected), `journalctl -u ssh` for `deployer`.

## 15. Rotating secrets

| Secret | Where | How | Effect |
|---|---|---|---|
| Authelia session secret | `shared/authelia/secrets/session_secret` | new value, `docker compose restart authelia` | everyone signs in again |
| Authelia storage key | `…/storage_encryption_key` | `docker compose run --rm authelia authelia storage encryption change-key` (Authelia's docs), then the file | none if done that way |
| A reviewer's password | users file | new digest (§8) | that person only |
| `PG_PASSWORD`, `PLANE_DB_PASSWORD` | `.env` | `ALTER ROLE … PASSWORD` inside the container first, then `.env`, then `docker compose up -d` (the image's variable only applies at first start) | short restart |
| `PLANE_SECRET_KEY`, `PLANE_LIVE_SECRET_KEY` | `.env` | new value, `docker compose up -d` | Plane sessions end |
| `PLANE_API_KEY`, `PLANE_WEBHOOK_SECRET` | `.env` | revoke in Plane, empty the keys, `python3 scripts/bootstrap.py --plane-only`, restart copilot-api | none |
| silo credentials (`S3_SECRET_ACCESS_KEY`) | `.env` | new value, `docker compose up -d` (silo, copilot-api and Plane's services read it) | short restart |
| backup R2 token | `.env` | new token in Cloudflare, `.env`, revoke the old one | none |
| `BACKUP_CRYPT_PASSWORD` | `.env` + the owner's password manager | new value: later copies use it; keep the old one while copies made with it are kept (30 days) | none |
| `MISTRAL_API_KEY` | `.env` | new key, `docker compose up -d copilot-api`, revoke the old | none |
| `LOCAL_LLM_API_KEY`, `EMBEDDINGS_API_KEY` (a model server that checks a token: vLLM `--api-key`) | `.env` (an older `.env`: `LMSTUDIO_API_KEY`, still read, ADR-078) | new token on the model server and in `.env`, `docker compose up -d copilot-api`; console Settings → Providers « Test connection » | René's model calls fail between the two |
| deployer's SSH key | `~deployer/.ssh/authorized_keys`, CircleCI context `production` | add the new key, update the context, run a deploy, remove the old key | none |
| Tailscale OAuth client | CircleCI context `production` | new client, secrets, revoke the old | none |
| GHCR read token (if used) | `~deployer/.docker/config.json` | new token, `docker login` again | none |

Never: a secret in the repo, the docs, a commit message, a CI log, or a command line (use files and prompts).

## 16. Production readiness

Done in the repo (2026-12-07, not run against anything):

- [x] Production overlay: images by tag, restart policies, health checks and memory limits on every service, only
      80/443 public, HTTPS with Let's Encrypt, HTTP → HTTPS, local stack unchanged.
- [x] One login (Authelia) on every public route; `Remote-*` stripped first; open routes listed; trust boundary
      tested (`api/tests/platform/test_prod_gate.py`) and hardened in the API (ambiguous header refused).
- [x] Silo for both apps' files (owner), private, no published port, console on loopback only; Plane uploads work.
- [x] CI: lint, tests, web build, docs, image builds, compose/shell/workflow checks.
- [x] CD written, manual only; automatic rollback on a failed health check.
- [x] Server bootstrap script (idempotent): deployer, Docker, swap, upgrades, time, ufw, layout, backup timer.
- [x] Backups (both databases, volumes incl. silo), retention, encrypted off-server copy, restore, fetch, restore
      test; demo bake/reset on the server.
- [x] is-a.dev files (set-up A) and the NS justification (set-up B).

Left, each « needs the owner's go »:

- [x] Server: 8 GB, on the tailnet (created by the owner, 2026-12-07); root only until the bootstrap.
- [ ] Bootstrap run on the server; Hetzner firewall checked.
- [x] Tailscale `tag:ci` + OAuth client; CircleCI context (2026-12-09: CI/CD moved off GitHub Actions, ADR-105).
- [ ] Off-server target: the R2 backup bucket, its token, lifecycle and lock rules, the passphrase kept off the server.
- [ ] The server's `.env`, Authelia's secrets and users file (names and passwords chosen by the owner).
- [ ] is-a.dev pull request (A) and the NS request (B).
- [ ] GHCR: public packages or a read token on the server.
- [ ] First CD run, Plane bootstrap, seed, pipeline, production certificates, golden bake.
- [ ] Plane accounts for the reviewers (option A, B or C of §8).
- [x] CD on push to main (CircleCI, after every check passes).
- [ ] Shellcheck and actionlint: not available on the preparing machine; CI's `prod` job runs both on the first
      push (fix what they report before the first deploy).
