"""The bench's API (`/console/bench/*`, ADR-120), one module per resource: `sessions`, `run`, `review`,
`turns`, `results`; `deps` holds what they share. Kept import-free: `main.py` mounts each router itself, and
the question generator imports `deps` without pulling the routes in.
"""
