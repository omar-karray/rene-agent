"""The title and the label every reader shows, in SQL (ADR-063): the PO's own when set, else the generated
one.

The SQL twin of `domain.changes.shown`, defined once here: a reader that shows a request's title or a theme's
label selects `request_title()` / `theme_label()` (labelled `title` / `label`, so its rows keep their names)
instead of the generated column. A reader that also needs the generated text (the request and theme pages,
« titre généré : … ») selects both columns and calls `domain.changes.shown`.
"""

from sqlalchemy import func
from sqlalchemy.sql.elements import Label

from app.db.models import CustomerRequest, Theme


def request_title() -> Label[str]:
    return func.coalesce(CustomerRequest.po_title, CustomerRequest.title).label("title")


def theme_label() -> Label[str]:
    return func.coalesce(Theme.po_label, Theme.label).label("label")
