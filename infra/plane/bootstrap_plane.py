# Plane v1.5.1 first-run configuration, idempotent. Runs INSIDE plane-api through Django's shell:
#   scripts/bootstrap.py prepends `CONFIG = {...}` and pipes this file to `python manage.py shell`.
# Never run it by hand without CONFIG. It replaces the manual god-mode / UI steps of docs/PLANE.md:
#   instance admin + setup flag · workspace + admin membership · personal API token · webhook to copilot-api ·
#   instance SMTP pointed at Mailpit.
# Rules: adopt what exists, never duplicate, never change an existing user's password. Values set in .env win
# (an API key or webhook secret from .env is registered in Plane as-is): a fresh volume reuses the same .env.
# Coupling: written against the v1.5.1 models (plane.db.models, plane.license.models); re-check on upgrade.
# Last stdout line: `@@BOOTSTRAP_RESULT@@ {json}` with the two secrets for .env; never print it elsewhere.
import json
import uuid

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from plane.authentication.utils.password import is_password_strong
from plane.db.models import APIToken, Profile, User, Webhook, Workspace, WorkspaceMember
from plane.license.models import Instance, InstanceAdmin, InstanceConfiguration
from plane.license.utils.encryption import decrypt_data, encrypt_data
from plane.utils.cache import invalidate_cache_directly

C = CONFIG  # noqa: F821 (injected by scripts/bootstrap.py)
ADMIN_ROLE = 20  # Plane's ROLE_CHOICES: 20 Admin, 15 Member, 5 Guest
TOKEN_LABEL = "po-copilot"


def say(status, what):
    print(f"  {status:<10} {what}", flush=True)


def fail(message):
    print(f"ERROR: {message}", flush=True)
    raise SystemExit(1)


def token_usable(token):
    """Mirror of Plane's APIKeyAuthentication: active, not expired, owner active, not soft-deleted."""
    expired = token.expired_at is not None and token.expired_at <= timezone.now()
    return token.deleted_at is None and token.is_active and not expired and token.user.is_active


with transaction.atomic():
    # ── Instance (registered by plane-api's entrypoint: register_instance) ──────────────────────────────
    instance = Instance.objects.first()
    if instance is None:
        fail("Plane instance is not registered yet: wait until plane-api is healthy (make wait).")

    # ── Instance admin user ─────────────────────────────────────────────────────────────────────────────
    email = C["admin_email"].strip().lower()
    user = User.objects.filter(email=email).first()
    if user is None:
        if not is_password_strong(C["admin_password"]):
            fail("PLANE_ADMIN_PASSWORD is too weak for Plane (zxcvbn score < 3).")
        # Same fields as Plane's god-mode sign-up (InstanceAdminSignUpEndpoint).
        user = User.objects.create(
            email=email,
            username=uuid.uuid4().hex,
            first_name=C["admin_first_name"],
            password=make_password(C["admin_password"]),
            is_password_autoset=False,
            is_active=True,
        )
        say("created", f"admin user {email} (password = PLANE_ADMIN_PASSWORD in .env)")
    else:
        same = user.check_password(C["admin_password"])
        say(
            "present",
            f"admin user {email}; password "
            + (
                "matches PLANE_ADMIN_PASSWORD"
                if same
                else "kept as is (not the .env value; `make plane-password`)"
            ),
        )

    profile, created = Profile.objects.get_or_create(user=user)
    if created:  # a profile we create skips Plane's onboarding screens and tours
        profile.is_onboarded = True
        profile.onboarding_step = {k: True for k in profile.onboarding_step}
        profile.is_tour_completed = True
        profile.is_navigation_tour_completed = True
        profile.company_name = C["workspace_name"]
        profile.save()
        say("created", "admin profile (onboarding done)")

    if InstanceAdmin.objects.filter(user=user, instance=instance).exists():
        say("present", "instance admin role (god-mode)")
    else:
        InstanceAdmin.objects.create(user=user, instance=instance, role=ADMIN_ROLE)
        say("created", "instance admin role (god-mode)")

    if instance.is_setup_done:
        say("present", "instance setup done")
    else:
        instance.is_setup_done = True
        instance.instance_name = C["workspace_name"]
        instance.is_telemetry_enabled = False
        instance.save()
        say("set", "instance setup done (telemetry off)")

    # ── Workspace + admin membership ────────────────────────────────────────────────────────────────────
    slug = C["workspace_slug"]
    workspace = Workspace.objects.filter(slug=slug).first()
    if workspace is None:
        if Workspace.all_objects.filter(slug=slug).exists():
            fail(f"workspace '{slug}' is soft-deleted in Plane: restore it or change PLANE_WORKSPACE_SLUG.")
        # No workspace_seed task: Plane's sample project would pollute the demo backlog.
        workspace = Workspace.objects.create(name=C["workspace_name"], slug=slug, owner=user)
        say("created", f"workspace '{slug}'")
    else:
        say("present", f"workspace '{slug}'")

    member = WorkspaceMember.objects.filter(workspace=workspace, member=user).first()
    if member is None:
        WorkspaceMember.objects.create(workspace=workspace, member=user, role=ADMIN_ROLE)
        say("created", "admin membership of the workspace")
    elif member.role != ADMIN_ROLE or not member.is_active:
        member.role, member.is_active = ADMIN_ROLE, True
        member.save()
        say("updated", "admin membership of the workspace (role admin, active)")
    else:
        say("present", "admin membership of the workspace")

    if profile.last_workspace_id is None:
        profile.last_workspace_id = workspace.id
        profile.save(update_fields=["last_workspace_id"])

    # ── Personal API token (PLANE_API_KEY) ──────────────────────────────────────────────────────────────
    api_key = C["api_key"]
    if api_key:
        token = APIToken.all_objects.filter(token=api_key).first()
        if token is None:
            APIToken.objects.create(
                token=api_key, label=TOKEN_LABEL, user=user, description="PO Copilot (bootstrap)"
            )
            say("created", "API token, registered with the PLANE_API_KEY value from .env")
        elif not token_usable(token):
            fail("PLANE_API_KEY in .env is revoked, expired or deleted in Plane: empty it in .env and rerun.")
        else:
            say("present", f"API token from .env (owner {token.user.email})")
    else:
        live = Q(expired_at__isnull=True) | Q(expired_at__gt=timezone.now())
        token = (
            APIToken.objects.filter(live, user=user, label=TOKEN_LABEL, is_active=True)
            .order_by("-created_at")
            .first()
        )
        if token is not None:
            say("adopted", f"existing API token '{TOKEN_LABEL}' -> .env")
        else:
            token = APIToken.objects.create(
                label=TOKEN_LABEL, user=user, description="PO Copilot (bootstrap)"
            )
            say("created", f"API token '{TOKEN_LABEL}' -> .env")
        api_key = token.token

    # ── Webhook to copilot-api (PLANE_WEBHOOK_SECRET); Plane's API key cannot create webhooks ─────────
    url, secret = C["webhook_url"], C["webhook_secret"]
    webhook = Webhook.objects.filter(workspace=workspace, url=url).first()
    if webhook is None:
        # issue + issue_comment; intake events are sent to every active webhook (bgtasks/webhook_task.py)
        webhook = Webhook(workspace=workspace, url=url, issue=True, issue_comment=True, is_active=True)
        if secret:
            webhook.secret_key = secret
        webhook.save()
        say("created", f"webhook -> {url}" + (" (secret from .env)" if secret else ""))
    else:
        changes = []
        if not webhook.is_active:  # Plane deactivates a webhook after repeated delivery failures
            webhook.is_active = True
            changes.append("re-activated")
        if not (webhook.issue and webhook.issue_comment):
            webhook.issue = webhook.issue_comment = True
            changes.append("work item + comment events on")
        if secret and webhook.secret_key != secret:
            webhook.secret_key = secret
            changes.append("secret set from .env")
        if changes:
            webhook.save()
            say("updated", f"webhook -> {url}: {', '.join(changes)}")
        else:
            say("present", f"webhook -> {url}")
    secret = webhook.secret_key

    # ── Instance e-mail (god-mode > Email): Mailpit, no auth, no TLS ────────────────────────────────────
    # InstanceConfiguration rows (read at send time, SKIP_ENV_VAR=1); same keys as configure_instance.
    smtp = {
        "ENABLE_SMTP": ("1", False),
        "EMAIL_HOST": (C["smtp_host"], False),
        "EMAIL_PORT": (str(C["smtp_port"]), False),
        "EMAIL_HOST_USER": ("", False),
        "EMAIL_HOST_PASSWORD": ("", True),
        "EMAIL_USE_TLS": ("0", False),
        "EMAIL_USE_SSL": ("0", False),
        "EMAIL_FROM": (C["email_from"], False),
    }
    changed = []
    for key, (value, encrypted) in smtp.items():
        row, _ = InstanceConfiguration.objects.get_or_create(
            key=key, defaults={"category": "SMTP", "is_encrypted": encrypted}
        )
        current = decrypt_data(row.value) if (row.is_encrypted and row.value) else (row.value or "")
        if current != value:
            row.value = encrypt_data(value) if row.is_encrypted else value
            row.save()
            changed.append(key)
    target = f"{C['smtp_host']}:{C['smtp_port']} from {C['email_from']}"
    say(
        "updated" if changed else "present",
        f"instance SMTP -> {target}" + (f" ({len(changed)} keys)" if changed else ""),
    )

# Plane caches these endpoints for 2 h (the plane-api healthcheck primes /api/instances/): without this,
# the web app and god-mode keep showing a fresh instance ("set up your instance") after a from-zero bootstrap.
for path in ("/api/instances/", "/api/instances/configurations/", "/api/instances/admins/"):
    invalidate_cache_directly(path=path, user=False)

print("@@BOOTSTRAP_RESULT@@ " + json.dumps({"api_key": api_key, "webhook_secret": secret}), flush=True)
