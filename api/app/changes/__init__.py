"""The PO's changes to the analysis (René v2 P3 and P6a, ADR-063, ADR-065): one module per operation (`ops/`:
rename, merge, move, delete, place), the shown title in SQL (`shown`), what a reset keeps of the PO's work
(`keep`), the change log and the proposals in Postgres (`store`), and the service that previews, proposes,
applies and undoes (`service`). The rules the operations share are pure, in `app/domain/changes.py`; the
chat's proposal graph is `graph.py`, the PO's endpoints `routes.py`.
"""
