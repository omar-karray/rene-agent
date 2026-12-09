"""What happened, and who did it (René v2 P4, ADR-064): the `activity_event` feed.

- `scope`: who acts and in which run, carried by the task that does the work (the `current_user` dependency,
  `runs.start_run`).
- `log`: the port (`ActivityLog`), its Postgres implementation, and `stage`, which writes events inside the
  transaction of the fact they record.
- `routes`: the feed's endpoints (the console's activity, the chat's run-end notices).
- `me`: `GET /me`, the signed-in person and their sign-out link, for the account menu (ADR-071).

The events' French text (René's digest, `get_activity`) is pure, in `app/domain/activity.py`.
"""
