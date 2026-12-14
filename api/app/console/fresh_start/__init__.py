"""The fresh start (owner, 2026-12-14): the beta's data wiped, the sign-in and the console's configuration
kept, the seed's input put back, so the owner reruns the whole pipeline on a clean workspace.

tables.py   which tables keep their rows and why (an explicit keep-list); every other table of the models is
            emptied, LangGraph's checkpoints too; the live database checked against both lists
plane.py    Plane: the seed's backlog, intake tickets and comments stay; every other work item, ticket and
            comment goes (René's, the samples', a person's); refused when a deletion would take a seed item
stores.py   storage (René's prefixes, both backends; never Plane's bucket) and Mailpit (every message)
plan.py     the snapshot of every store, the plan's text, the refusals, the wipe in its order

`python -m app.console.fresh_start plan|counts|wipe --yes`, run by `infra/prod/fresh-start.sh` (as `deployer`
on the server, docs/DEPLOY.md « Fresh start »), which takes a backup first, then seeds and reindexes. Never
from a screen: an operator's tool, like `restore.sh`.
"""


class Refused(Exception):
    """The fresh start cannot be done safely now; raised before anything is written, with the reasons."""
