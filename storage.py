"""Email message storage — in-memory and SQLite backends."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class Path:
    mailbox: str = ""
    domain: str = ""
    relays: list[str] = field(default_factory=list)
    params: str = ""

    def address(self) -> str:
        return f"{self.mailbox}@{self.domain}"

    def to_dict(self) -> dict:
        return {
            "Relays": self.relays,
            "Mailbox": self.mailbox,
            "Domain": self.domain,
            "Params": self.params,
        }


@dataclass
class MIMEPart:
    headers: dict[str, list[str]] = field(default_factory=dict)
    body: str = ""
    size: int = 0
    mime: Optional[MIMEBody] = None

    def to_dict(self) -> dict:
        return {
            "Headers": self.headers,
            "Body": self.body,
            "Size": self.size,
            "MIME": self.mime.to_dict() if self.mime else None,
        }


@dataclass
class MIMEBody:
    parts: list[MIMEPart] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"Parts": [p.to_dict() for p in self.parts]}


@dataclass
class Content:
    headers: dict[str, list[str]] = field(default_factory=dict)
    body: str = ""
    size: int = 0
    mime: Optional[MIMEBody] = None

    def to_dict(self) -> dict:
        return {
            "Headers": self.headers,
            "Body": self.body,
            "Size": self.size,
            "MIME": self.mime.to_dict() if self.mime else None,
        }


@dataclass
class Raw:
    from_addr: str = ""
    to: list[str] = field(default_factory=list)
    data: str = ""
    helo: str = ""

    def to_dict(self) -> dict:
        return {
            "From": self.from_addr,
            "To": self.to,
            "Data": self.data,
            "Helo": self.helo,
        }


@dataclass
class Message:
    id: str = ""
    from_path: Optional[Path] = None
    to: list[Path] = field(default_factory=list)
    content: Optional[Content] = None
    created: Optional[datetime] = None
    raw: Optional[Raw] = None

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "From": self.from_path.to_dict() if self.from_path else None,
            "To": [t.to_dict() for t in self.to],
            "Content": self.content.to_dict() if self.content else None,
            "Created": self.created.isoformat() if self.created else None,
            "Raw": self.raw.to_dict() if self.raw else None,
        }


class Storage:
    """Thread-safe in-memory message store."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._messages: list[Message] = []
        self._index: dict[str, Message] = {}

    def store(self, msg: Message) -> str:
        """Assign an ID, record the time, and save the message. Returns the ID."""
        msg.id = str(uuid.uuid4())
        msg.created = datetime.now(timezone.utc)
        with self._lock:
            self._messages.append(msg)
            self._index[msg.id] = msg
        return msg.id

    def list(self, start: int, limit: int) -> tuple[list[Message], int]:
        """Return a page of messages (newest first) and the total count."""
        with self._lock:
            total = len(self._messages)
            newest_first = list(reversed(self._messages))
        if start >= total:
            return [], total
        return newest_first[start : start + limit], total

    def get(self, msg_id: str) -> Optional[Message]:
        with self._lock:
            return self._index.get(msg_id)

    def delete(self, msg_id: str) -> bool:
        with self._lock:
            if msg_id not in self._index:
                return False
            del self._index[msg_id]
            self._messages = [m for m in self._messages if m.id != msg_id]
            return True

    def delete_all(self) -> None:
        with self._lock:
            self._messages = []
            self._index = {}

    def count(self) -> int:
        with self._lock:
            return len(self._messages)


# ── Deserialization helpers ──────────────────────────────────────────────────

def _path_from_dict(d: dict) -> Path:
    return Path(
        mailbox=d.get("Mailbox", ""),
        domain=d.get("Domain", ""),
        relays=d.get("Relays", []),
        params=d.get("Params", ""),
    )


def _mime_body_from_dict(d: dict) -> MIMEBody:
    return MIMEBody(parts=[_mime_part_from_dict(p) for p in d.get("Parts", [])])


def _mime_part_from_dict(d: dict) -> MIMEPart:
    return MIMEPart(
        headers=d.get("Headers", {}),
        body=d.get("Body", ""),
        size=d.get("Size", 0),
        mime=_mime_body_from_dict(d["MIME"]) if d.get("MIME") else None,
    )


def _message_from_dict(d: dict) -> Message:
    from_path = _path_from_dict(d["From"]) if d.get("From") else None
    to = [_path_from_dict(t) for t in d.get("To", [])]

    content = None
    if d.get("Content"):
        c = d["Content"]
        content = Content(
            headers=c.get("Headers", {}),
            body=c.get("Body", ""),
            size=c.get("Size", 0),
            mime=_mime_body_from_dict(c["MIME"]) if c.get("MIME") else None,
        )

    raw = None
    if d.get("Raw"):
        r = d["Raw"]
        raw = Raw(
            from_addr=r.get("From", ""),
            to=r.get("To", []),
            data=r.get("Data", ""),
            helo=r.get("Helo", ""),
        )

    created = datetime.fromisoformat(d["Created"]) if d.get("Created") else None

    return Message(
        id=d.get("ID", ""),
        from_path=from_path,
        to=to,
        content=content,
        created=created,
        raw=raw,
    )


# ── SQLite backend ───────────────────────────────────────────────────────────

class SQLiteStorage:
    """SQLite-backed message store with the same interface as Storage."""

    _SCHEMA = """
        CREATE TABLE IF NOT EXISTS messages (
            id      TEXT PRIMARY KEY,
            created TEXT NOT NULL,
            data    TEXT NOT NULL
        )
    """

    def __init__(self, path: str = "mailsnitch.db") -> None:
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.execute(self._SCHEMA)
        self._conn.commit()

    def store(self, msg: Message) -> str:
        msg.id = str(uuid.uuid4())
        msg.created = datetime.now(timezone.utc)
        with self._lock:
            self._conn.execute(
                "INSERT INTO messages (id, created, data) VALUES (?, ?, ?)",
                (msg.id, msg.created.isoformat(), json.dumps(msg.to_dict())),
            )
            self._conn.commit()
        return msg.id

    def list(self, start: int, limit: int) -> tuple[list[Message], int]:
        with self._lock:
            total = self._conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            rows = self._conn.execute(
                "SELECT data FROM messages ORDER BY created DESC LIMIT ? OFFSET ?",
                (limit, start),
            ).fetchall()
        return [_message_from_dict(json.loads(r[0])) for r in rows], total

    def get(self, msg_id: str) -> Optional[Message]:
        with self._lock:
            row = self._conn.execute(
                "SELECT data FROM messages WHERE id = ?", (msg_id,)
            ).fetchone()
        return _message_from_dict(json.loads(row[0])) if row else None

    def delete(self, msg_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM messages WHERE id = ?", (msg_id,))
            self._conn.commit()
        return cur.rowcount > 0

    def delete_all(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM messages")
            self._conn.commit()

    def count(self) -> int:
        with self._lock:
            return self._conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
