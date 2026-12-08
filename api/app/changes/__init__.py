"""The PO's changes to the analysis (René v2 P3, ADR-063): the shown title in SQL (`shown`), the change log
and the proposals in Postgres (`store`), and the service that proposes, applies and undoes (`service`). The
rules themselves are pure, in `app/domain/changes.py`; the chat's proposal graph is `app/graphs/changes.py`.
"""
