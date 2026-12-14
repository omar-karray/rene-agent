---
title: "Sign-in, sessions and roles"
description: "How René's own sign-in gate works: the forward-auth check in front of the web and the API, sessions, lockouts, the write guard and the two roles."
sidebar:
  order: 25
---

René has its own sign-in. There is no separate identity service: the API keeps the accounts and the sessions, and the reverse proxy asks it, for every request to a protected route, whether the person is signed in. This page describes the gate, the sessions, the protections around the sign-in and the two roles.

## The gate

Traefik is the only HTTP entry point. Two middlewares guard René's routes:

- `remote-strip` deletes every `Remote-*` header a client sent (`Remote-User`, `Remote-Groups`, `Remote-Name`, `Remote-Email`) on every entry point, so a client cannot name itself.
- `rene-gate` is a forward-auth: Traefik asks `GET /auth/forward` on the API (over the stack's network, never through its own public route). On 200, Traefik copies the four `Remote-*` headers the API returned onto the request, and the web or the API sees who is calling. A refused page load gets a 302 to `/connexion?rd=…`; a refused API call gets a 401.

The sign-in route has a third middleware, `sign-in-rate`: 10 requests a minute per client address, before any password work.

Locally the gate covers `copilot-web` and `copilot-api`; online it covers every public route. `AUTH_GATE` is on by default; set to `off`, the API answers 200 to everything and every request is the person `local`, with every right. A loopback entry point named `ops` (127.0.0.1:8081) has no gate: Traefik strips `Remote-*`, then names the request itself `ops`, an administrator. Scripts, `make e2e` and the health checks use it.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: A request through the gate
  accDescr: A browser request reaches Traefik, which strips any Remote headers the client sent and asks the René API at the forward-auth route. If the person is signed in, the API answers 200 with the person's headers and Traefik passes the request to the web application or the API. Otherwise a page load gets a redirect to the sign-in page and an API call gets a 401.
  browser[Browser]
  strip[Traefik<br/>strips Remote headers]
  check[René API<br/>forward-auth check]
  app[Web or API<br/>sees the person]
  denied[302 to the sign-in page<br/>or 401]
  browser --> strip --> check
  check -->|200 and headers| app
  check -->|not signed in| denied
  class browser src
  class strip,check,app step
  class denied po
```

<figcaption>Every request is stripped of client-sent identity, then checked by René's API before it reaches the web or the API.</figcaption>
</figure>

## Routes

The routes live in `api/app/auth/routes.py`.

| Route | What it does |
|---|---|
| `POST /auth/sign-in` | Body `{username, password, remember, returnTo}`. Answers 200 `{redirect}` and sets the session cookie. The `Origin` is checked, and `returnTo` is accepted only on René's own names. |
| `POST /auth/sign-out` | Ends the session. |
| `GET /auth/session` | Who is here: `gate`, `signed_in`, `username`, `name`, `group`. The sign-in page reads it. |
| `GET /auth/forward` | The gate's check, called by Traefik. |
| `GET /me` | The signed-in person: `username`, `name`, `email`, `groups`, `gated`, `can_act`. |

## Tables

| Table | Holds |
|---|---|
| `auth_account` | `username`, display name, optional e-mail, group (`admins` or `reviewers`), the argon2id password hash, `disabled` |
| `auth_session` | Only the SHA-256 of the cookie's token, the account, `remember`, `created_at`, `last_seen_at`, `expires_at` |
| `auth_attempt` | Every sign-in attempt: time, name typed, client address, outcome |

## Sessions and protections

The numbers are in `api/app/auth/policy.py` and the rules that apply them in `regulation.py`.

- A session lasts 12 hours at most and ends after 2 hours without a request. When a sign-in asks to be remembered (the API supports it; the sign-in page does not offer it), the session lasts 30 days with no inactivity limit.
- The cookie is `HttpOnly` and `SameSite=Lax`; over https it is `Secure` and named `__Secure-rene_auth`. Only the token's SHA-256 is stored, and every sign-in issues a new token.
- Five wrong passwords for one account within 10 minutes lock it for 15 minutes. A per-address throttle (20 failures in 10 minutes) stops a guesser spreading over many names. An address the account has signed in from before counts only its own failures, so a stranger's guesses never lock the account for its owner. An unknown name costs the same work as a known one, and is counted the same way.
- Two password checks run at a time; a third waits two seconds, then gets 503 `busy`.
- Security clocks read the real clock, never the demo clock (`DEMO_NOW`).

## The write guard

Every write (POST, PUT, PATCH, DELETE) is checked by `api/app/auth/guard.py` before its route runs:

1. With the gate on, a write needs a person; without one it is refused with 403 `session_required`.
2. A write from a browser must come from René's own pages: `Origin` is René's, or `Sec-Fetch-Site` is `same-origin`; else 403 `origin`. A request with neither header is not a browser's (a script through `ops`) and passes, since rule 1 already asked for the gate's person.

Three routes prove who calls them by other means and are outside the guard: the sign-in, the sign-out and the Plane webhook (an HMAC signature).

## Roles

| Group | May |
|---|---|
| `admins` | Act everywhere, console included |
| `reviewers` | Read the console, use the product and the chat; change nothing in the console |

The rule is enforced in the API, not only in the web: a console action sent by hand by a reviewer gets a 403. With the gate on, a request without a person is anonymous and no administrator.

Each chat thread and each guided analysis session belongs to the person who signed in (`chat_thread.username`; one guided session per person, with a claim of 30 minutes on the feedback being worked on).

## Accounts

Accounts are managed from the command line, never from a screen: `python -m app.auth.accounts add|passwd|disable|list|import|unlock`. The `make` targets are `user-add`, `user-passwd`, `user-unlock` and `users`; `make migrate` creates the two accounts named in `.env` when they are missing; `make auth-activity` reads the attempts on a server. See [Commands](/core/commands/). The demo bake keeps accounts and never sessions; a reset signs everyone out ([The demo world](/core/demo-world/)).

## Related

- [Stack](/core/stack/): where Traefik and the gate sit in the services.
- [Trust](/core/trust/): the guarantees a reviewer relies on.
- [API](/core/api/): the route groups.
- [Signing in](/app/signing-in/): the sign-in as a person sees it.
