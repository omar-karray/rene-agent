# Plane in the stack (v1.5.1)

Plane plays the SaaS's backlog tool: work items, Intake (triage queue), comments, webhooks.
It runs inside the unified compose stack (`plane-*` services) behind Traefik at **http://plane.localhost**.

## Facts established by spike S1 (source: the v1.5.1 tag of `makeplane/plane`)

| Topic | Fact | Consequence for PO Copilot |
|---|---|---|
| Release | v1.5.1 (2026-11-25), images `makeplane/plane-*:v1.5.1`, amd64 + arm64 | Pinned in `docker-compose.yml` |
| Env | Copied from `deployments/cli/community/{docker-compose.yml,variables.env}` | `x-plane-env` in compose |
| API base | `/api/v1/workspaces/{slug}/…`, header `X-API-Key` | One place: `PlaneClient` |
| Work items | `/projects/{project_id}/work-items/` (legacy `/issues/` still routed) | Use `work-items` |
| Comments | `/projects/{project_id}/work-items/{id}/comments/` | |
| Intake | `/projects/{project_id}/intake-issues/` (project flag `intake_view`) | |
| Webhooks | Only in the app API (session auth), **not** with an API key | Created by `make bootstrap` (Django shell in `plane-api`) |
| Webhook security | Private targets blocked by an SSRF check unless allow-listed: `WEBHOOK_ALLOWED_HOSTS=copilot-api` | Set in compose |
| Webhook signature | `X-Plane-Signature` = HMAC-SHA256 hex of the JSON body, secret per webhook | Verified in `app/webhooks.py` |
| Instance e-mail | `InstanceConfiguration` rows (`ENABLE_SMTP`, `EMAIL_*`, password encrypted), read at send time | Set to Mailpit by `make bootstrap` |
| Rate limit | `API_KEY_RATE_LIMIT`, default `60/minute`, configurable | Raised to `300/minute` (`PLANE_API_RATE_LIMIT`) for seeding |
| Storage | Uploads use presigned **POST** (not supported by R2); `create_bucket` creates `uploads` at boot | Our shared silo, aliased `plane-minio`; uploads work (ADR-023) |
| Backdating | `created_at` is `auto_now_add=True` (`TimeAuditModel`): a value sent through the API is silently ignored | Measured by `scripts/spike_plane.py` (fails); dates live in our database (owner decision, T2.3) |

## Facts established by T3.1 (`PlaneClient`, recorded in `api/tests/fixtures/plane/`)

| Topic | Fact | Consequence for PO Copilot |
|---|---|---|
| Pagination | Lists are cursor-paginated: `per_page`, `cursor`, answer `next_page_results` + `next_cursor` | `PlaneClient._all` follows the cursors |
| External ids | A work-item list filtered by `external_source` + `external_id` returns **that one item** (not a page), 404 if none | `find_work_item`: our idempotency handle for seeding and the push |
| Duplicates | Creating with a taken external id answers 409 `{"error", "id"}` | `PlaneConflict.existing_id` |
| Intake | `external_source` / `external_id` are ignored on intake create | `create_intake_item` PATCHes them on the intake's work item afterwards |
| Intake detail | `issue_detail.state` is the whole state object (`group: triage`), where lists send its id | Normalised to the id in `WorkItem` |
| Comments | Carry `external_source` / `external_id` | Seeded comments are idempotent too |
| Rate limit | 429 with `X-RateLimit-Reset` (epoch seconds) and `X-RateLimit-Remaining` | Wait for the reset (1-60 s), at most two waits |
| Pages | No pages endpoint in the public API (404) | The Cadenza wiki stays in `seed/docs`, read as files |
| Intake sender (T2.3) | `source` / `source_email` are ignored on intake create (always `IN_APP`, `None`); a comment's actor is the API key's user | Sender and date travel on a fixed first line, `<p>De : Name &lt;email&gt; · 2026-11-02 09:30+01:00</p>` (`app/connectors/relay.py`); ingestion stores the date in our database |
| Stored HTML (T2.3) | Intake and comment HTML come back verbatim; a work item's `description_html` comes back wrapped in `<div>`; `description_stripped` drops paragraph breaks | Ingestion parses the HTML (`parse_relayed`), never the stripped text |
| Blank description (T2.3) | `description_html: ""` on create answers 400 | `NewWorkItem` sends `<p></p>`, Plane's own empty value |
| Pending intake (T2.3) | Not in the work-item list, and `GET work-items/{id}` answers 404; the intake list's `issue_detail` carries the external id | Seeding reads both lists once instead of one lookup per item |
| Ingest keys (T3.2) | Intake and comment ids are stable UUIDs; there is no project-wide comment list | `source_ref` = intake id / comment id; comments are read one work item at a time (25 calls for CAD) |
| Ingest dates (T3.2) | Spot-check: intake `9ff33d5d…` has `created_at` 2026-12-03T16:57Z (seeding), its relay line says `2026-10-07 15:18+02:00` | `feedback.received_at` = the relay date (stored 2026-10-07 13:18 UTC); `created_at` only when there is no relay line |

## First-run setup: automated by `make bootstrap`

`make setup` (or `make bootstrap` on a running stack) configures Plane with no click, idempotently.
`scripts/bootstrap.py` (host) pipes `infra/plane/bootstrap_plane.py` into `python manage.py shell` inside
`plane-api`, with the `.env` values prepended on stdin (never on a command line). It runs in one transaction and
uses Plane's own models, so it works on a fresh volume and on an instance someone already set up by hand.

| Step | What `make bootstrap` does | Existing state |
|---|---|---|
| Instance admin | Creates user `PLANE_ADMIN_EMAIL` with password `PLANE_ADMIN_PASSWORD` (same fields as god-mode sign-up), an onboarded profile, the god-mode admin role, `is_setup_done` (telemetry off) | Adopted; **its password is never changed** (bootstrap says whether it matches `.env`) |
| Workspace | Creates `PLANE_WORKSPACE_SLUG` (`cadenza`, name *Cadenza*) and the admin's membership (role Admin). No Plane sample project | Adopted; membership promoted to Admin if needed |
| API key | `PLANE_API_KEY` empty: adopts the admin's active token labelled `po-copilot`, else creates one, and writes it to `.env`. Set: registers that exact value in Plane if missing | Never duplicated; a revoked/expired `.env` key is an error (empty it and rerun) |
| Webhook | Webhook to `http://copilot-api:8000/webhooks/plane`, events work items + comments (Intake events go to every active webhook). Secret: from `.env` if set, else Plane's and written to `.env` | Re-activated if Plane disabled it after failed deliveries; `.env` secret wins |
| E-mail | Instance SMTP (god-mode > Email): `mailpit:1025`, no auth, no TLS/SSL, sender `Plane Cadenza <PLANE_EMAIL_FROM>` | Overwritten with these values |
| Cache | Invalidates Plane's 2 h cache of `/api/instances/` (else the UI would still offer the first-run screens) | |
| copilot-api | `docker compose up -d --no-deps copilot-api` (recreated only if `.env` changed), then checks it holds the webhook secret | |
| Checks | Plane REST `/api/v1/users/me/` with the key, copilot-api `/health`, both through Traefik | |

`.env` is the source of truth: bootstrap only **fills empty** `PLANE_API_KEY` / `PLANE_WEBHOOK_SECRET` and never
overwrites a value. After `make nuke` the same `.env` re-creates the same admin, key and secret.
`make status` shows the counts (workspace, tokens, webhooks, admins, SMTP host). Run `uv run scripts/spike_plane.py`
afterwards: every check passes except the two backdating ones (see below).

Admin password: `make plane-password` runs Plane's interactive `reset_password` for `PLANE_ADMIN_EMAIL`; keep
`PLANE_ADMIN_PASSWORD` in `.env` in sync if you want `.env` to stay the place to find it.

Coupling: the container script uses Plane v1.5.1 internals (models `User`, `Profile`, `Workspace`,
`WorkspaceMember`, `APIToken`, `Webhook`, `Instance`, `InstanceAdmin`, `InstanceConfiguration`, helpers
`encrypt_data`, `invalidate_cache_directly`). Re-run `make bootstrap` twice and the spike on every Plane upgrade.

### Plane e-mail and the Mailpit inbox

Plane's own mails (invites, password resets, notifications) go to Mailpit, visible at http://mail.localhost.
Mailpit is also the demo's **customer-feedback inbox**, so Mailpit auto-tags every message from `PLANE_EMAIL_FROM`
with the tag `plane` (`MP_TAG` in `docker-compose.yml`). Rule for the future `MailpitClient` (T3.1): ingest only
messages addressed to the support inbox (`support@cadenza.test`) and skip anything tagged `plane`.
Test path: `docker compose exec plane-api python manage.py test_email someone@cadenza.test`.

### Manual fallback (if the bootstrap breaks after a Plane upgrade)

1. **Instance admin**: open http://plane.localhost/god-mode/ and create the admin with `PLANE_ADMIN_EMAIL` /
   `PLANE_ADMIN_PASSWORD`. Skip the optional screens.
2. **Workspace**: sign in at http://plane.localhost and create workspace **Cadenza**, URL slug **`cadenza`**.
3. **API key**: profile settings → *Personal access tokens* → create `po-copilot`, no expiry → `.env` `PLANE_API_KEY=`.
4. **Webhook**: workspace *Settings* → *Webhooks* → URL `http://copilot-api:8000/webhooks/plane`, individual events
   **Work items** and **Work item comments**; copy the secret shown once → `.env` `PLANE_WEBHOOK_SECRET=`.
5. **E-mail**: god-mode → *Email*: host `mailpit`, port `1025`, no username/password, security none,
   sender `Plane Cadenza <noreply@cadenza.test>`.
6. `docker compose up -d copilot-api`, then `uv run scripts/spike_plane.py`.

### Backdating

The spike's two backdating checks fail by design of Plane: `created_at` is `auto_now_add=True` (`TimeAuditModel`), so
the REST API silently ignores a `created_at` sent on create. Owner decision (T2.3): Plane keeps its own
`created_at`; a relayed ticket or comment carries when the customer wrote it on its first line
(`De : Name <email> · 2026-11-02 09:30+01:00`), and ingestion stores that date in our database.
