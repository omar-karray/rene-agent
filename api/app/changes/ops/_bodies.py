"""The fields rev 2's operation bodies share (ADR-117, plan §3c), first fixed by layer 1's contract.

The contract wrote every rev 2 body here before its logic, so the API document listed each action from the
start; each body has since moved into its operation's module as its `Args` (`release.py`'s `ReleaseArgs`…).
What stays is what several of them share:
- a need's sentence and quotes, bounded as the reading writes them (`analysis/reading/schema.py`): the PO's
  own follow the same bounds, and each quote must also be verbatim in the feedback, which the operation
  checks (`not_verbatim`), not the body;
- the PO's note on a bug (her reason for « ne sera pas corrigé », her severity's note), kept in the history.

The rules the bodies follow: an operation that creates a row names it by an id reserved before it exists,
left out of a body to be reserved by the service (`ops.base.Operation.reserves`); the PO's choices are values
the code validates (`release`'s « Plus tard » / « Sans suite »), never the model's; what code computes
(centroids, vectors, user problems, run ids, the quotes joined by `merge_needs`, the needs' kind under
`reclassify`) is never a field.
"""

from typing import Annotated

from pydantic import Field

from app.analysis.reading.schema import MAX_QUOTES, STATEMENT_MAX, STATEMENT_MIN

Statement = Annotated[str, Field(min_length=STATEMENT_MIN, max_length=STATEMENT_MAX)]
Quote = Annotated[str, Field(min_length=1)]
Quotes = Annotated[tuple[Quote, ...], Field(min_length=1, max_length=MAX_QUOTES)]
Note = Annotated[str, Field(min_length=1, max_length=1000)]  # the PO's reason, kept in the history
