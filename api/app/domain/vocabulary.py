"""The closed vocabularies every layer shares: defined once here, imported by the seed, scoring and the API.

`app/db/models.py` mirrors them as `StrEnum`s (SQLAlchemy and the migrations need real enums);
`tests/test_vocabulary.py` fails if the two ever drift apart.
"""

from typing import Literal, get_args

Segment = Literal["smb", "mid", "enterprise"]
Channel = Literal["email", "intake", "comment", "inapp"]
FeedbackKind = Literal["bug", "feature_request", "ux", "question", "praise", "churn_risk"]

SEGMENTS: tuple[Segment, ...] = get_args(Segment)
CHANNELS: tuple[Channel, ...] = get_args(Channel)
FEEDBACK_KINDS: tuple[FeedbackKind, ...] = get_args(FeedbackKind)
