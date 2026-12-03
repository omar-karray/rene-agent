"""Thin typed clients for the PO's tools (rule 8): Plane (backlog, intake, comments), Mailpit (support inbox).

Each module is the only place that knows its service's URLs: callers get typed values and the module's errors.
Storage, the third connector, lives in `app/core/storage.py`.
"""
