"""René's own sign-in gate (ADR-122): accounts, sessions, regulation, and the forward-auth Traefik asks.

The contract the rest of the app reads does not change (ADR-071): Traefik deletes every `Remote-*` header a
client sends, asks `GET /auth/forward` whether the request may pass, and copies the answer's `Remote-User`,
`Remote-Groups`, `Remote-Name` and `Remote-Email` onto it; `app/activity/scope.py::current_user` and
`roles.py` read them as before. What this package adds is who answers.

- `policy`: the numbers (session 12 h, inactivity 2 h, « rester connecté » 30 days, five failures in ten
  minutes lock an account for fifteen, the per-address throttle) and the pure rules that apply them; the
  clock.
- `passwords`: argon2id in PHC form (Authelia's digests verify as they are); the same work for unknown names.
- `rules`: the forward-auth's table, per host and path, deny by default (ported from Authelia's
  `access_control`).
- `store`: the three tables (`auth_account`, `auth_session`, `auth_attempt`) behind one protocol.
- `gate`: signing in, resolving a session, the forward decision: the security logic, on an injected store,
  hasher and clock.
- `routes`: `POST /auth/sign-in`, `POST /auth/sign-out`, `GET /auth/session`, `GET /auth/forward`.
- `accounts`: the CLI, `python -m app.auth.accounts` (add, passwd, disable, enable, revoke, list, import,
  ensure-env, check).

Security clocks read the real clock (`policy.real_clock`), never `DEMO_NOW` (a deliberate exception to rule
13, as ADR-109's): a frozen demo clock would make every session eternal or dead.
"""
