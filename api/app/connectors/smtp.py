"""SMTP sender (T8.3): the weekly digest goes out through Mailpit's SMTP (`SMTP_HOST`, `SMTP_PORT`, compose:
`mailpit:1025`), the same server seeding speaks to (`seed/load.py`).

A thin, typed client (rule 8): `send` takes a built `EmailMessage` and either delivers it or raises
`SmtpError`. `smtplib` blocks, so it runs in a worker thread. Mailpit accepts any sender and recipient without
authentication; it delivers nowhere outside itself, and `make demo-reset` restores its mailbox (rule 13).
"""

import asyncio
import smtplib
from email.message import EmailMessage
from typing import Protocol

TIMEOUT_S = 10.0


class SmtpError(Exception):
    """The SMTP server refused the message or could not be reached."""


class MailSender(Protocol):
    async def send(self, message: EmailMessage) -> None: ...


class SmtpSender:
    def __init__(self, host: str, port: int, timeout: float = TIMEOUT_S) -> None:
        self._host, self._port, self._timeout = host, port, timeout

    def _send(self, message: EmailMessage) -> None:
        with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as smtp:
            smtp.send_message(message)

    async def send(self, message: EmailMessage) -> None:
        try:
            await asyncio.to_thread(self._send, message)
        except (smtplib.SMTPException, OSError) as e:  # OSError: refused, unreachable, timeout
            raise SmtpError(f"SMTP {self._host}:{self._port}: {type(e).__name__}: {e}") from e
