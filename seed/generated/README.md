# seed/generated/

Batches written by the feedback generator (TC.7, ADR-050): `gen-<date>-<time>-<tag>.yaml`, one per run of
the console's « Generate » page (`/console/generate`) or of `python -m app.seedgen`.

Each file holds the run's settings and seed, the model and prompt versions, the tokens spent, the new
fictional accounts, the items with their intended labels (the shape of `seed/labels.json`), the items the
checks dropped, and each item's review state (pending, accepted, rejected, edited, loaded).

The frozen dataset (`seed/data`, `seed/labels.json`) never reads this folder. Items reach René only through
« Load accepted », which sends them into their channels; the PO then runs Ingest from the Runs page.

The folder is mounted writable into `copilot-api` (`./seed/generated:/repo/seed/generated`); the rest of
`seed/` stays read-only.
