"""SMTP server that captures all incoming mail into Storage."""

from __future__ import annotations

import email
import logging
from email import policy as email_policy

import contextlib
import socket

from aiosmtpd.controller import Controller

from storage import Content, MIMEBody, MIMEPart, Message, Path, Raw, Storage


class _Controller(Controller):
    """aiosmtpd Controller with a Windows-compatible readiness probe.

    On Windows, connecting to 0.0.0.0 raises WinError 10049. We connect
    to 127.0.0.1 instead so the bind address can still be 0.0.0.0.
    """

    def _trigger_server(self) -> None:
        host = "127.0.0.1" if self.hostname in ("0.0.0.0", "") else self.hostname
        with contextlib.ExitStack() as stk:
            s = stk.enter_context(socket.create_connection((host, self.port), 1.0))
            s.send(b"")

logger = logging.getLogger(__name__)


def _parse_path(addr: str) -> Path:
    addr = addr.strip()
    if "@" in addr:
        mailbox, domain = addr.split("@", 1)
    else:
        mailbox, domain = addr, ""
    return Path(mailbox=mailbox, domain=domain)


def _parse_mime(msg) -> MIMEBody:
    """Recursively convert an email.message.Message into a MIMEBody."""
    parts = []
    for part in msg.iter_parts():
        headers: dict[str, list[str]] = {}
        for key in set(part.keys()):
            headers[key] = part.get_all(key, [])

        try:
            raw_payload = part.get_payload(decode=True)
            if raw_payload is not None:
                charset = part.get_content_charset() or "utf-8"
                body = raw_payload.decode(charset, errors="replace")
            else:
                body = part.get_payload() or ""
                if not isinstance(body, str):
                    body = ""
        except Exception:
            body = ""

        mime_part = MIMEPart(headers=headers, body=body, size=len(body))
        if part.is_multipart():
            mime_part.mime = _parse_mime(part)
        parts.append(mime_part)
    return MIMEBody(parts=parts)


class _MailHandler:
    def __init__(self, store: Storage) -> None:
        self._store = store

    async def handle_DATA(self, server, session, envelope) -> str:
        raw_data = envelope.content.decode("utf-8", errors="replace")
        msg = email.message_from_string(raw_data, policy=email_policy.compat32)

        # Collect headers (preserve multiple values per key)
        headers: dict[str, list[str]] = {}
        for key in set(msg.keys()):
            headers[key] = msg.get_all(key, [])

        # Body and MIME
        if msg.is_multipart():
            body = ""
            mime = _parse_mime(msg)
        else:
            raw_payload = msg.get_payload(decode=True)
            if raw_payload is not None:
                charset = msg.get_content_charset() or "utf-8"
                body = raw_payload.decode(charset, errors="replace")
            else:
                body = msg.get_payload() or ""
                if not isinstance(body, str):
                    body = ""
            mime = None

        content = Content(headers=headers, body=body, size=len(raw_data), mime=mime)
        from_path = _parse_path(envelope.mail_from)
        to_paths = [_parse_path(t) for t in envelope.rcpt_tos]

        message = Message(
            from_path=from_path,
            to=to_paths,
            content=content,
            raw=Raw(
                from_addr=envelope.mail_from,
                to=list(envelope.rcpt_tos),
                data=raw_data,
                helo=session.host_name or "",
            ),
        )
        msg_id = self._store.store(message)
        logger.info("Message stored id=%s from=%s", msg_id, envelope.mail_from)
        return "250 OK"


class SMTPServer:
    """Wraps aiosmtpd Controller so it can be started/stopped easily."""

    def __init__(self, host: str, port: int, store: Storage) -> None:
        self._host = host
        self._port = port
        self._store = store
        self._controller: Controller | None = None

    def start(self) -> None:
        handler = _MailHandler(self._store)
        self._controller = _Controller(handler, hostname=self._host, port=self._port)
        self._controller.start()
        logger.info("SMTP server listening on %s:%d", self._host, self._port)

    def stop(self) -> None:
        if self._controller:
            self._controller.stop()
            self._controller = None
