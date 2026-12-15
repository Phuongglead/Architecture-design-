"""Mail subsystem (UC04): ``IMailService`` and its implementations.

``ConsoleMailService`` (default) logs the message and keeps it in ``outbox`` so
the demo and the tests can read the reset link without a mail server.
``SmtpMailService`` sends through any SMTP relay.
"""
from __future__ import annotations

import logging
import smtplib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from email.message import EmailMessage

from app.core.config import Settings

log = logging.getLogger("ai_lecturer.mail")


@dataclass(frozen=True)
class Mail:
    to: str
    subject: str
    body: str


class IMailService(ABC):
    @abstractmethod
    def send(self, mail: Mail) -> None: ...


class ConsoleMailService(IMailService):
    def __init__(self) -> None:
        self.outbox: list[Mail] = []

    def send(self, mail: Mail) -> None:
        self.outbox.append(mail)
        log.warning("\n--- mail to %s ---\nSubject: %s\n\n%s\n---", mail.to, mail.subject, mail.body)


class SmtpMailService(IMailService):
    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def send(self, mail: Mail) -> None:
        msg = EmailMessage()
        msg["From"] = self._s.mail_from
        msg["To"] = mail.to
        msg["Subject"] = mail.subject
        msg.set_content(mail.body)
        with smtplib.SMTP(self._s.smtp_host, self._s.smtp_port, timeout=15) as smtp:
            smtp.starttls()
            if self._s.smtp_user:
                smtp.login(self._s.smtp_user, self._s.smtp_password)
            smtp.send_message(msg)


def create_mail_service(settings: Settings) -> IMailService:
    if settings.mail_backend == "smtp":
        return SmtpMailService(settings)
    return ConsoleMailService()
