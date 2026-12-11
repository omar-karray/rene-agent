"""Who may sign in, managed from a terminal (ADR-122): `python -m app.auth.accounts <command>`.

    add <username> --group admins|reviewers [--name …] [--email …]   a new account
    passwd <username>              a new password; every session of the account ends
    disable <username>             refused at sign-in from now on, its sessions ended; `enable` undoes it
    revoke <username>              its sessions ended (signed out everywhere), nothing else changes
    list                           every account: name, group, e-mail, disabled (never a hash)
    import <file | ->              Authelia's users file (YAML): the accounts it holds that René lacks
    ensure-env                     the local stack's two accounts from `.env` (`make migrate`), when missing
    check                          exit 1 unless one enabled admin exists (`infra/prod/deploy.sh`)

A password is never an argument (it would show in `ps` and the shell's history): `add` and `passwd` read it
from the variable named by `--password-env`, from stdin with `--password-stdin`, or ask twice. Nothing here
prints a password or a hash.

**Import.** Authelia's file (`users: {<name>: {displayname, email, password, groups, disabled}}`): an
argon2id digest is kept as it is (it verifies unchanged, so every reviewer keeps their password); the group is
`admins` when listed, else `reviewers` when listed; an account René already has is left as it is (a password
changed here is never rolled back). A user with another kind of digest, no known group or a name René refuses
is skipped and said.
"""

import argparse
import asyncio
import getpass
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from app.auth.passwords import MIN_PASSWORD, Passwords, is_phc_argon2id
from app.auth.store import AuthStore, NewAccount
from app.db.models import AuthGroup

USERNAME = re.compile(r"[A-Za-z0-9._@-]{1,64}")  # the column's CHECK (0035): no comma, no space
ENV_ACCOUNTS = (  # `.env` keys of the local stack's two accounts (scripts/gen-env.sh)
    ("AUTH_ADMIN_USERNAME", "AUTH_ADMIN_PASSWORD", AuthGroup.ADMINS, "Admin (local)"),
    ("AUTH_REVIEWER_USERNAME", "AUTH_REVIEWER_PASSWORD", AuthGroup.REVIEWERS, "Reviewer (local)"),
)


class Refused(ValueError):
    """A command refused, with why (printed, exit 1)."""


def checked_username(name: str) -> str:
    if not USERNAME.fullmatch(name):
        raise Refused(f"username {name!r}: 1 to 64 of A-Z a-z 0-9 . _ @ -")
    return name


def checked_password(password: str) -> str:
    if len(password) < MIN_PASSWORD:
        raise Refused(f"password: at least {MIN_PASSWORD} characters")
    return password


def checked_email(email: str | None) -> str | None:
    email = (email or "").strip().lower() or None
    if email is not None and (len(email) > 254 or not re.fullmatch(r"[^@\s,]+@[^@\s,]+\.[^@\s,]+", email)):
        raise Refused(f"e-mail {email!r} is not an address")
    return email


async def add(
    store: AuthStore,
    passwords: Passwords,
    username: str,
    group: AuthGroup,
    password: str,
    name: str | None = None,
    email: str | None = None,
) -> None:
    if await store.find_account(checked_username(username)):
        raise Refused(f"{username} exists already")
    digest = passwords.hash(checked_password(password))
    display = (name or "").strip()[:128] or None
    await store.add_account(NewAccount(username, display, checked_email(email), group, digest))


# ── Authelia's users file ────────────────────────────────────────────────────────────────────────────────


@dataclass
class Imported:
    added: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)  # René has them already: left as they are
    skipped: list[tuple[str, str]] = field(default_factory=list)  # (username, why)


def group_of(groups: object) -> AuthGroup | None:
    listed = set(groups) if isinstance(groups, list) else set()
    if AuthGroup.ADMINS.value in listed:
        return AuthGroup.ADMINS
    return AuthGroup.REVIEWERS if AuthGroup.REVIEWERS.value in listed else None


def why_not(username: str, entry: Any) -> str | None:
    """Why a users file's entry cannot be imported, or None."""
    if not USERNAME.fullmatch(username):
        return "a name René refuses (A-Z a-z 0-9 . _ @ -, at most 64)"
    if not isinstance(entry, dict):
        return "not a user entry"
    if not is_phc_argon2id(str(entry.get("password", ""))):
        return "its password is not an argon2id digest"
    if group_of(entry.get("groups")) is None:
        return "in neither admins nor reviewers"
    return None


async def import_users(store: AuthStore, text: str) -> Imported:
    users = (yaml.safe_load(text) or {}).get("users") or {}
    if not isinstance(users, dict):
        raise Refused("not an Authelia users file: no `users:` mapping")
    report = Imported()
    for username, entry in users.items():
        name = str(username)
        if why := why_not(name, entry):
            report.skipped.append((name, why))
            continue
        if await store.find_account(name):
            report.kept.append(name)
            continue
        try:
            email = checked_email(entry.get("email"))
        except Refused as refused:
            report.skipped.append((name, str(refused)))
            continue
        display = str(entry.get("displayname") or "").strip()[:128] or None
        group = group_of(entry.get("groups"))
        assert group is not None  # why_not checked it
        await store.add_account(NewAccount(name, display, email, group, str(entry["password"])))
        if entry.get("disabled") is True:
            await store.set_disabled(name, True)
        report.added.append(name)
    return report


# ── The local stack's accounts ───────────────────────────────────────────────────────────────────────────


async def ensure_env(store: AuthStore, passwords: Passwords, env: Mapping[str, str]) -> list[str]:
    """The `.env`'s admin and reviewer, created when missing (an existing one is never changed: a password set
    with `passwd` stays). Keys left empty are skipped. Returns the usernames created."""
    made = []
    for user_key, password_key, group, display in ENV_ACCOUNTS:
        username, password = env.get(user_key, "").strip(), env.get(password_key, "")
        if not username or not password or await store.find_account(username):
            continue
        await add(store, passwords, username, group, password, name=display)
        made.append(username)
    return made


# ── The command line ─────────────────────────────────────────────────────────────────────────────────────


def read_password(args: argparse.Namespace) -> str:
    if args.password_env:
        if not (value := os.environ.get(args.password_env, "")):
            raise Refused(f"${args.password_env} is empty")
        return value
    if args.password_stdin:
        return sys.stdin.readline().rstrip("\n")
    first = getpass.getpass("password: ")
    if first != getpass.getpass("again: "):
        raise Refused("the two passwords differ")
    return first


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(prog="python -m app.auth.accounts", description=__doc__.split("\n")[0])
    commands = cli.add_subparsers(dest="command", required=True)
    added = commands.add_parser("add", help="a new account")
    added.add_argument("username")
    added.add_argument("--group", required=True, choices=[g.value for g in AuthGroup])
    added.add_argument("--name")
    added.add_argument("--email")
    changed = commands.add_parser("passwd", help="a new password; the account's sessions end")
    changed.add_argument("username")
    for command in (added, changed):
        source = command.add_mutually_exclusive_group()
        source.add_argument("--password-env", metavar="VAR", help="read the password from this variable")
        source.add_argument(
            "--password-stdin", action="store_true", help="read the password's line from stdin"
        )
    for name, about in (
        ("disable", "refused at sign-in, sessions ended"),
        ("enable", "may sign in again"),
        ("revoke", "every session ended"),
    ):
        commands.add_parser(name, help=about).add_argument("username")
    commands.add_parser("list", help="every account (never a hash)")
    imported = commands.add_parser("import", help="Authelia's users file: the accounts René lacks")
    imported.add_argument("file", help="the YAML file, or - for stdin")
    commands.add_parser(
        "ensure-env", help="the local stack's two accounts from the environment, when missing"
    )
    commands.add_parser("check", help="exit 1 unless one enabled admin exists")
    return cli


async def run(args: argparse.Namespace, store: AuthStore, passwords: Passwords) -> str:
    """One command; its report (never a password or a hash). Raises `Refused`."""
    match args.command:
        case "add":
            await add(
                store,
                passwords,
                args.username,
                AuthGroup(args.group),
                read_password(args),
                name=args.name,
                email=args.email,
            )
            return f"added {args.username} ({args.group})"
        case "passwd":
            digest = passwords.hash(checked_password(read_password(args)))
            if not await store.set_password(args.username, digest):
                raise Refused(f"no account {args.username}")
            return (
                f"password changed for {args.username}; sessions ended: {await store.revoke(args.username)}"
            )
        case "disable" | "enable":
            if not await store.set_disabled(args.username, args.command == "disable"):
                raise Refused(f"no account {args.username}")
            ended = await store.revoke(args.username) if args.command == "disable" else 0
            return f"{args.command}d {args.username}" + (f"; sessions ended: {ended}" if ended else "")
        case "revoke":
            return f"sessions ended for {args.username}: {await store.revoke(args.username)}"
        case "list":
            rows = [
                f"{a.username:<24} {a.group.value:<10} {'disabled' if a.disabled else 'enabled':<9} "
                f"{a.display_name or '-'} <{a.email or '-'}>"
                for a in await store.accounts()
            ]
            return "\n".join(rows) or "no account"
        case "import":
            source = sys.stdin if args.file == "-" else None
            text = source.read() if source else await asyncio.to_thread(Path(args.file).read_text, "utf-8")
            report = await import_users(store, text)
            lines = [f"imported {len(report.added)}: {' '.join(report.added) or '-'}"]
            lines.append(f"already here, kept as they are {len(report.kept)}: {' '.join(report.kept) or '-'}")
            lines += [f"skipped {name}: {why}" for name, why in report.skipped]
            return "\n".join(lines)
        case "ensure-env":
            made = await ensure_env(store, passwords, os.environ)
            return (
                f"local accounts created: {' '.join(made)}" if made else "local accounts: nothing to create"
            )
        case "check":
            if not any(a.group is AuthGroup.ADMINS and not a.disabled for a in await store.accounts()):
                raise Refused(
                    "no enabled admin account: nobody could sign in to act (docs/DEPLOY.md « Accounts »)"
                )
            return "an enabled admin account exists"
    raise Refused(f"unknown command {args.command}")


async def main(argv: list[str]) -> int:
    from app.auth.store import SqlAuthStore
    from app.db.session import dispose_engine, get_sessionmaker

    args = parser().parse_args(argv)
    try:
        print(await run(args, SqlAuthStore(get_sessionmaker()), Passwords()))
        return 0
    except Refused as refused:
        print(f"refused: {refused}", file=sys.stderr)
        return 1
    finally:
        await dispose_engine()


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
