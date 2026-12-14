"""« Écrire »: the tester's own feedback, no model (owner's report R4, ADR-109).

The tester chooses the channel, the account (a canon one, or none), who signs (one of that account's
contacts),
the kind they mean it to be, the subject (e-mail, Intake ticket), the backlog item a Plane comment sits under,
and types the text. Code fills only what the loader needs and nobody chose: the batch and item ids, the date
(the flow's clock, as a generated item's: `sample.dated`), the sender of a feedback with no account (a neutral
`.test` address that matches no account, so ingest attributes it to none), and the source ref the loader
derives
from the item's id. No customer fact is invented: the labels nobody chose (sentiment, urgency, need, module
outside a comment) stay neutral, and the item says it was a person's (`origin: tester`).

The item is a one-item batch file like a generated one (`provider` and `model` empty, no prompt, no call), so
it goes through the same review step and the same send (`review_item`, `load_accepted`).
"""

from datetime import datetime
from typing import Self
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.vocabulary import Channel, FeedbackKind
from app.seed.world import segment_of
from app.seedgen.batch import Batch, GenAuthor, GenItem, Labels, Usage, item_id, new_batch_id
from app.seedgen.canon import Canon
from app.seedgen.plan import GenerateSettings
from app.seedgen.writers import outcome_for

MAX_TEXT = 4000  # characters: a long e-mail (the review's bound too)
MAX_SUBJECT = 200
WITH_SUBJECT: frozenset[Channel] = frozenset({"email", "intake"})
NO_ACCOUNT = GenAuthor(name="Client sans compte", email="client@sans-compte.test", role="", new=True)


class WriteBody(BaseModel):
    """What the tester chose and wrote: customer data, kept as text (rule 11)."""

    model_config = ConfigDict(extra="forbid")

    channel: Channel
    kind: FeedbackKind  # what they mean it to be: the item's label, never sent to a channel
    account_id: str | None = None  # a canon account; None: a customer with no account
    author: str | None = None  # one of the account's contacts, by name; required with an account
    subject: str | None = Field(default=None, max_length=MAX_SUBJECT)  # e-mail and Intake ticket only
    comment_on: str | None = None  # BL-xx: the backlog item a Plane comment sits under, comments only
    text: str = Field(min_length=1, max_length=MAX_TEXT)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the text is empty")
        return value

    @model_validator(mode="after")
    def _channel_fields(self) -> Self:
        if self.channel in WITH_SUBJECT and not (self.subject or "").strip():
            raise ValueError(f"a {self.channel} needs a subject")
        if self.channel not in WITH_SUBJECT and self.subject:
            raise ValueError(f"a {self.channel} has no subject")
        if (self.channel == "comment") != bool(self.comment_on):
            raise ValueError("a comment, and only a comment, names the backlog item it sits under")
        if (self.account_id is None) != (self.author is None):
            raise ValueError("an account comes with who signs, and who signs with their account")
        return self


class WriteRefused(ValueError):
    """The body names an account, a contact or a backlog item the canon does not have."""


def written_batch(body: WriteBody, canon: Canon, at: datetime, tz: ZoneInfo, taken_tags: list[str]) -> Batch:
    """The tester's feedback as a one-item batch, dated `at` (see the module doc). Raises `WriteRefused`."""
    account = next((a for a in canon.world.accounts if a.id == body.account_id), None)
    if body.account_id is not None and account is None:
        raise WriteRefused(f"no account {body.account_id!r} in the canon")
    author = NO_ACCOUNT
    if account is not None:
        contact = next((c for c in account.contacts if c.name == body.author), None)
        if contact is None:
            raise WriteRefused(f"{body.author!r} is not a contact of {account.id}")
        author = GenAuthor(
            name=contact.name, email=contact.email, role=contact.role, persona=contact.persona, new=False
        )
    target = next((b for b in canon.world.backlog if b.id == body.comment_on), None)
    if body.comment_on is not None and target is None:
        raise WriteRefused(f"no backlog item {body.comment_on!r} in the canon")
    batch_id, tag = new_batch_id(at, 0, taken_tags)
    iid = item_id(tag, 1)
    text = body.text.strip()
    words = len(text.split())
    item = GenItem(
        id=iid,
        channel=body.channel,
        account_id=account.id if account else "",
        account_name=account.name if account else "",
        new_account=False,
        author=author,
        subject=body.subject.strip() if body.subject and body.channel in WITH_SUBJECT else None,
        body=text,
        comment_on=target.id if target else None,
        comment_on_title=target.title if target else None,
        days_ago=0,
        time=at.astimezone(tz).strftime("%H:%M:%S"),
        words=(words, words),
        labels=Labels(
            id=iid,
            channel=body.channel,
            account_id=account.id if account else "",
            segment=segment_of(canon.world, account.seats) if account else None,
            author_email=author.email,
            days_ago=0,
            kind=body.kind,
            expected_outcome=outcome_for(body.kind),
            backlog_match=None,
            flags=[],
            sentiment=0.0,
            urgency=1,
            module=target.module if target else "",
            need="",
        ),
        origin="tester",
    )
    return Batch(
        batch=batch_id,
        tag=tag,
        created_at=at,
        settings=GenerateSettings(
            count=1, channels={body.channel: 1}, kinds={body.kind: 1}, window_days=1, seed=0
        ),
        provider="",
        model="",
        prompts={},
        usage=Usage(calls=0, input_tokens=0, output_tokens=0),
        seconds=0.0,
        accounts=[],
        items=[item],
        dropped=[],
    )
