"""The product's display name and its two lines (ADR-048), in one place.

Every user-visible text written by code takes the name from here: the evidence line of a story in Plane
and in its Markdown export (`app/stories/delivery/render.py`), the weekly digest's sender, subject and
signature (`app/screens/digest.py`), the API's title on its OpenAPI page, the console's catalogue. Prompts are
files (rule 6) and name the agent themselves.

Technical identifiers are not branding and stay as they are: service names (`copilot-api`), hostnames
(`copilot.localhost`), the storage bucket `po-copilot`, and above all Plane's `external_source = po-copilot`
(`app/stories/delivery/plane.py`), the key that keeps a story already pushed from being pushed twice.
"""

NAME = "René"

# Full line: home pages and descriptions.
TAGLINE = {
    "fr": f"{NAME}, le copilote des Product Owners de Cadenza",
    "en": f"{NAME}, the Product Owners' copilot at Cadenza",
}

# Short line: the header subtitle under the name.
SHORT = {"fr": "Le copilote des PO", "en": "The POs' copilot"}
