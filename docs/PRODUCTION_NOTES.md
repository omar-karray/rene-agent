# Production notes: what the production lane must cover

Internal notes, collected along the way and handed to the agent that runs the production lane. Never published
(rule 14). Nothing here has started: the lane waits for the owner's go.

**Target:** the whole stack (one docker compose, Traefik in front) runs as production on a Hetzner server. The
self-hosted model server stays a separate machine reached as the `local` provider (ADR-055, « LLM = swappable
provider »).

## Asked by the owner

- **2026-12-07 · CI/CD.**
  - CI on every push and pull request: `make lint`, `make test`, the web build, the docs link check, the image
    builds. All offline: no model server, no secrets.
  - CD on merge to main: images built, tagged and pushed to a registry; then on the server: pull, migrate,
    restart through compose, health check.
- **2026-12-08 · Tests in CI: a test-quality pass (« TQ pass ») first.**
  - 3,451 tests today: too many for a fast CI, and some test behaviour that no longer exists or repeat each other.
  - A TQ pass, after the deploy (not now, time): keep straightforward, useful tests of the code as written today;
    remove stale and redundant ones; keep the guards that matter (domain logic, the model contracts, security gates).
  - Today `make test` gates every deploy: CircleCI's `deploy` job requires `api` (which runs `make lint-api`
    and `make test`), `web`, `docs` and `prod` (ADR-105). The TQ pass (2026-12-10) trims the suite and its time.
- **2026-12-07 · One login for the whole demo stack.**
  - One sign-in gets the demo visitor into everything: the product (web), Plane, and the other tools behind Traefik
    (the developer console, Mailpit, BookStack, Prefect, as relevant).
  - To decide in the lane:
    - **The gate:** Traefik forward-auth in front of every route, or another gate.
    - **Plane's own accounts:** Plane keeps its own users. Either Plane accepts the same identity (Plane's
      OIDC/SSO, if the deployed edition supports it), or the gate signs the visitor into a fixed demo user. Check
      the running Plane version.
    - **Which routes stay open** (webhooks from Plane and Mailpit, health checks).
    - **Credentials** are secrets (env/CI), never in the repo.

- **2026-12-07 · Named accounts and a trace of who did what.**
  - The owner gives each reviewer of the jury's team (three people) and themself a username and a password. Each
    one signs in once (SSO) and reaches the product, the console and the tools behind Traefik.
  - Every action is traced to its person: who asked René what, who launched a run, who renamed, approved or
    pushed to Plane, who changed a model setting, who loaded a generated batch.
  - **Lead's recommendation, to confirm in the lane: Authelia.**
    - Proportionate: one container, users in a file (argon2 hashes, from the secrets), sessions on the parent
      domain, logout, optional TOTP. It plugs into Traefik as a forward-auth middleware, the entry point the stack
      already has.
    - It passes the signed-in person to the apps as headers (`Remote-User`, `Remote-Name`, `Remote-Groups`).
      Traefik strips those headers from incoming requests, so only the gate can set them.
    - Weighed: Authentik (a full identity provider with an admin UI and its own audit, but Postgres, Redis and a
      worker for four users), Keycloak (heavier still), Traefik basic auth (no sessions, no logout), oauth2-proxy
      (needs an external identity provider).
  - **The trace is ours, not the gate's.** Authelia logs sign-ins only. The API reads `Remote-User` on every
    request and records it with each action:
    - `run` (who launched it), `chat_thread` (whose conversation), `change_log` (beside `actor`), story approvals
      and Plane pushes, `model_assignment` changes, generator loads, console resets;
    - and P4's `activity_event` (René v2 plan §5.7) gets a `user` column from the start, so one feed answers
      « who did what, when ». A console page lists it, filtered by person.
    - Locally (no gate), the user is `local`.
  - **Per-person settings then move server side:** the PO's chat model (P2 keeps it in the browser until there are
    accounts), the focus and the threads per person.
  - **Plane:** reviewers either get their own Plane accounts (if Plane's edition accepts the same identity) or see
    Plane through René only. Our writes to Plane go through one API key, so the trace of who approved a push stays
    in our log.
  - Passwords and the users file are secrets: never in the repo, never in the docs. The reviewers' names stay out
    of the repo and the docs too (rule 14).

- **2026-12-07 · Domain names from is-a.dev, done the pro way with Hetzner and Cloudflare.**
  - One parent name, `rene.is-a.dev`, and the parts under it, e.g. `app.rene.is-a.dev` (or the parent itself
    for the app), `console.rene.is-a.dev`, `auth.rene.is-a.dev` (Authelia's portal), `plane.rene.is-a.dev`, as
    needed: `docs.…`, `cadenza.…`. One parent lets Authelia's session cookie sit on `rene.is-a.dev`, so one
    sign-in covers every part.
  - How is-a.dev works (its docs, read 2026-12-07): a pull request adds one JSON file per name to the public
    `is-a-dev/register` repository; a nested name is a dotted file name (`console.rene.json`). NS records
    (delegating `rene.is-a.dev` to our own Cloudflare zone) are granted only on a justification, at the
    maintainers' discretion; many nested names is one of the reasons they list.
  - **To settle in the lane, two set-ups:**
    - **A. DNS only (works without NS):** A records to the server, Traefik gets Let's Encrypt certificates per
      name, the Hetzner firewall opens 80/443 only. The server's public IP is then in DNS and in the public
      register file: normal for a public site, and the reason the firewall and SSH (Tailscale only) matter.
    - **B. Our own Cloudflare zone (needs NS granted):** Cloudflare in front (proxy, TLS at the edge, WAF), or a
      Cloudflare Tunnel so the server opens no port at all and its IP stays private. To check first: whether
      Cloudflare's free plan accepts `rene.is-a.dev` as a zone.
    - Not the mixed case: is-a.dev's own `proxied: true` on nested names, because an edge certificate for
      `*.is-a.dev` does not cover `console.rene.is-a.dev` (two levels). To verify if it is ever considered.
  - Start with A, ask for NS with the list of names as the justification, move to B if granted.
  - The docs site stays on Cloudflare Workers; whether it can answer on `docs.rene.is-a.dev` depends on B.
  - Rule 14 holds: the server's IP and the private hostnames stay out of our repo and docs (the register file is
    is-a.dev's, public by nature).

- **2026-12-07 · Prepare the server first.**
  - A `deployer` user (not root) owns the stack and the deploys, with its own SSH key and only the rights it needs
    (the docker group, the stack's folder).
  - Then the base set-up of the machine (below), before any deploy.

- **2026-12-09 · Beta on the Hetzner server (owner).** V2 is closed; after the docs, a **beta release** goes to the
  server so the demo and the docs can be sent; the owner refines it little by little until the final release. The
  server is a **CAX21** (ARM64, 4 vCPU, 8 GB, Nuremberg): images are `linux/arm64`. Images: CD on GitHub first (its
  ARM runner); if that is slow or unavailable, build on the Mac (native ARM64) and push to the registry
  (`make release`, `infra/prod/release.sh`). Going in over SSH is fine when needed. The domain name is decided
  later (is-a.dev set-up A stays ready).

## The server (read-only check by the lead, 2026-12-07)

Reached over Tailscale SSH as root (the SSH alias is in the owner's SSH config; never written in the repo). Tailscale
asks for a browser sign-in check before root logs in: fine for a person, impossible for CI. CD therefore needs its own
way in, e.g. the `deployer` user with a key, or a Tailscale tag/ACL rule without the check for that user only.

| | Found |
|---|---|
| OS | Ubuntu 26.04.1 LTS, kernel 7.0 |
| CPU / RAM | 2 vCPU, 3.7 GiB RAM, **no swap** |
| Disk | 38 GB, 6 % used |
| Docker | **not installed** |
| Users | root only (no regular user) |
| Firewall | `ufw` inactive (a Hetzner cloud firewall, if any, not checked) |
| SSH | sshd active; Tailscale present |

**Memory is the risk.** The local stack at rest uses about **2.0 GiB** over 17 containers (measured 2026-12-07 with
`docker stats`; BookStack and Prefect not running): Plane's worker alone 715 MiB, then plane-api, copilot-api,
plane-live, plane-beat and the message queue at 140–170 MiB each. On 3.7 GiB with no swap, that leaves little for an
analysis run, BookStack and Prefect, and none for building images. So: **build the images in CI, never on the
server**; add swap (2–4 GiB) as a safety net; and decide whether to move up to an 8 GB plan before production.

**Base set-up to do** (the lane's first step, after the owner's go):

1. `deployer` user, SSH key, docker group; root login over plain SSH off (Tailscale SSH stays the person's way in).
2. Docker Engine and the compose plugin from Docker's own repository.
3. Swap file; unattended security upgrades; time sync.
4. Firewall: only 80/443 public (Traefik), SSH over the tailnet only; check the Hetzner cloud firewall too.
5. The stack's folder, its `.env` from the secrets, the registry login for pulling images.

## Readiness checklist (lead's list, 2026-12-07)

- Secrets: in the CI system and the server's env, never in the repo; `make env` stays the local path.
- Postgres backups (both databases: ours with pgvector, Plane's) with a tested restore; silo (S3) data too.
- TLS through Traefik (real hostnames instead of `*.localhost`).
- Restart policies and health checks on every service.
- Logs readable from one place.
- Demo determinism (rule 13): `make demo-bake` / `demo-reset` must still work on the server, or have a server
  equivalent.

## Constraints already known

- **ADR-056, run liveness:** each run holds a session-level Postgres advisory lock. A connection pooler in front of
  Postgres (PgBouncer) must be in **session** mode; transaction mode drops the locks, and every run would look
  dead. Each open run uses one extra database connection.
- **ADR-055, embeddings:** search and analysis depend on the model server; vectors from two runtimes are never
  mixed (`make embeddings-reembed` to switch).
- **Rule 12:** no raw PII to a cloud LLM; embeddings never go through a cloud API.
- **Rule 14:** private hostnames and IPs (the server's, the model server's) stay out of published docs and the repo.

- **2026-12-07 · Production shape (owner's decisions, after the lead's advice).**
  - **Files on silo, as in the local stack** (owner, after first choosing R2): the 8 GB server has room, and R2
    has neither the presigned POST Plane uses for every upload nor object versioning. R2 stays an option as the
    encrypted off-server backup target only.
  - **Postgres stays on the server**, next to the apps (both databases). Considered and set aside: Postgres on the
    model server over the tailnet. Many short queries per page would each pay the tailnet's round trip (Plane is
    chatty, LangGraph saves at every step), the whole stack would stop with a home machine, ADR-056's session
    locks would drop on network blips, and the backups would sit at home. The model server stays the only service
    outside the stack: its calls are few and slow, so the network does not show.
  - **8 GB server plan** recommended (≈ 2.0 GiB at rest on 3.7 GiB with no swap, before runs and images).

## Prepared in the repo (2026-12-07)

The production lane's preparation, inside the repo only: nothing was run against the server, DNS, is-a.dev,
Cloudflare or a registry (each needs the owner's go). Runbook and checklist: **`docs/DEPLOY.md`** (internal);
decision: **ADR-071**.

- Overlay `infra/prod/compose.prod.yml` (+ `env.prod.example`, `traefik/dynamic.yml`): images by tag from GHCR,
  restart + health check + memory limit on every service (6.7 GiB of limits, sized for the 8 GB server the owner
  created), Let's Encrypt (set-up A), HTTP → HTTPS, `*.localhost` routers on a loopback entry point, only 80/443
  public. Silo for both apps' files, private (no published port, console on loopback only).
- **2026-12-07 · Storage: silo, not R2 (owner).** R2 was decided in the morning and dropped the same day: it has no
  presigned POST, which Plane v1.5.1 uses for every browser upload, and the 8 GB server has room for silo
  (~100 MB). R2 stays only as the off-server backup target (encrypted rclone copies, lifecycle + bucket lock).
- One login: `infra/prod/authelia/` (configuration template, `users.example.yml`); `Remote-*` stripped at the entry
  point before forward-auth; `current_user` refuses an ambiguous header; `api/tests/platform/test_prod_gate.py`.
- CI: `.github/workflows/ci.yml` gains the web build, the image builds (no push) and a `prod` job (compose config,
  shellcheck, actionlint). CD: `.github/workflows/cd.yml`, manual only.
- Server: `infra/prod/bootstrap.sh` (idempotent, not run); `deploy.sh` (activate, rollback, status); `backup.sh` /
  `restore.sh` (both databases, volumes incl. silo, encrypted off-server copy; verify, fetch, full, golden = the
  server's demo bake/reset).
- is-a.dev: `infra/prod/is-a-dev/` (set-up A files with `<SERVER_IPV4>`, the NS justification for set-up B).
- **2026-12-08 · Reviewers' access: kept simple (owner).** Accounts created by hand in the server's Authelia users
  file (DEPLOY.md §8), `reviewers` group, password handed over out of band; no outbound mail service, password
  reset by e-mail stays off. To check on the running Authelia version: sign-in by e-mail address instead of a
  username (a config line, adopted if supported). Plane: a Plane account each, with the **same e-mail and the same password** as the gate (owner, 2026-12-08): one command, `make reviewer-add` (prompts once, hidden; Authelia entry with its argon2 hash + Plane user created in `plane-api`'s `manage.py shell` as bootstrap does, member of the Cadenza workspace; password on stdin, never on a command line), and `make reviewer-remove` (disables both, the trace stays). Two sign-ins remain (the gate, then Plane's own page once per browser): true single sign-on into Plane needs a paid Plane edition. Built in the gate rehearsal lane, tried locally first. Proposed by the lead,
  awaiting the owner's go: ~~`/console` and `/api/console/*` for `admins` only~~ → **owner, 2026-12-08: the console stays open to reviewers; some areas get admin-only gates (Settings and others, the owner's list to come)**, built in the app from Authelia's `Remote-Groups` (API: 403 on the gated routes; console: those areas locked or read-only for reviewers; locally, no gate = admin); a second factor for `admins`, password
  only for `reviewers`; a local « gate rehearsal » (Authelia + HTTPS on local names, test users, its mail in Mailpit;
  own ADR, since it bends the one-stack rule) to try all of it before the server.
