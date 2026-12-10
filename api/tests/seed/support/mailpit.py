"""Helpers other test files import, moved out of `tests/test_seed_load.py` (TQ pass)."""

from app.connectors.mailpit import MailpitClient, MailSummary


class FakeMailpit(MailpitClient):
    def __init__(self) -> None:
        super().__init__("http://mailpit.test")
        self.ids: list[str] = []

    async def search(self, query: str) -> list[MailSummary]:
        return [
            MailSummary.model_validate(
                {
                    "ID": str(n),
                    "MessageID": m,
                    "From": {"Address": "x@y.test"},
                    "To": [],
                    "Subject": "",
                    "Created": "2026-12-10T10:00:00Z",
                    "Tags": [],
                }
            )
            for n, m in enumerate(self.ids)
        ]
