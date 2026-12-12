"""The offline suite runs as the ungated stack (`AUTH_GATE=off`): every request is `local`, an admin, as
before the gate (ADR-122). The gate's own tests set it on explicitly (`tests/auth/support.py`)."""

import os

os.environ.setdefault("AUTH_GATE", "off")
