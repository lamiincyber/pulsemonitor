"""Outgoing e-mail abstraction.

Only a console implementation ships today (development / portfolio setting,
no SMTP credentials). An SMTP or provider-based sender only has to implement
``EmailSender`` and be returned by ``get_email_sender``.
"""

import logging
from dataclasses import dataclass
from typing import Protocol

logger = logging.getLogger("pulsemonitor.email")


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    body: str


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class ConsoleEmailSender:
    def send(self, message: EmailMessage) -> None:
        logger.info("E-mail to=%s subject=%r\n%s", message.to, message.subject, message.body)


def get_email_sender() -> EmailSender:
    return ConsoleEmailSender()
