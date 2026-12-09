"""The feedback generator (TC.7, ADR-050): a development tool for the owner, outside René.

René reads customer feedback; this package writes more of it, fictional, so the owner can re-run René's
pipeline on new data from the console. It is not one of René's graphs: René never calls it, it never reads
René's database, and nothing René does depends on it.

What it reads, and only that (`canon.py`): the fictional Cadenza canon (`seed/world/*.yaml`), the Cadenza wiki
(`seed/docs/`), the writing guide (`seed/WRITING_GUIDE.md`) and the PO's settings. What it never touches: the
canon itself (it only invents what is new: companies, people, needs, bugs), the database (read), and any
customer text, which never goes into a prompt. The frozen dataset's texts are read by code only, locally, to
refuse a draft that repeats one (`checks.py`).

The model is the cloud one (`mistral`), through `app/core/llm.py` like every call (rules 2 and 3). Rule 12's
gate needs a redactor for a cloud client: here it is `guard.CanonGuard`, which refuses any text not built from
the canon whitelist and still scrubs e-mail addresses and phone numbers. That guard unlocks this client only:
René's router has no redactor and still refuses the cloud model (TT.1).

The flow (`graph.py`): plan (code) → context (code) → invent_companies (model) → draft (model) → check (code,
one redraft) → write (code, `seed/generated/<batch>.yaml`). The PO reviews the batch in the console
(`/console/generate`), then loads what they accepted into the channels (`loader.py`).

One product door (ADR-109): Flux's « Recevoir un retour client » (`sample.py`) runs the same start, review and
load on one random item the PO reviews, then finds the feedback ingest made of it through ingest's own store.
René's graphs still never call the generator.
"""
