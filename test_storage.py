"""Unit tests for the Storage class."""

import pytest

from storage import Content, Message, Path, Raw, Storage


def _make_msg(from_addr: str = "sender@example.com") -> Message:
    mailbox, domain = from_addr.split("@", 1)
    return Message(
        from_path=Path(mailbox=mailbox, domain=domain),
        to=[Path(mailbox="rcpt", domain="example.com")],
        content=Content(
            headers={"Subject": ["Test"]},
            body="hello world",
            size=11,
        ),
        raw=Raw(from_addr=from_addr, to=["rcpt@example.com"], data="raw", helo="localhost"),
    )


def test_store_assigns_id_and_created():
    s = Storage()
    msg = _make_msg()
    msg_id = s.store(msg)
    assert msg_id != ""
    assert msg.id == msg_id
    assert msg.created is not None


def test_get_returns_stored_message():
    s = Storage()
    msg_id = s.store(_make_msg())
    result = s.get(msg_id)
    assert result is not None
    assert result.id == msg_id


def test_get_missing_returns_none():
    s = Storage()
    assert s.get("nonexistent") is None


def test_list_newest_first():
    s = Storage()
    id1 = s.store(_make_msg("first@example.com"))
    id2 = s.store(_make_msg("second@example.com"))
    items, total = s.list(0, 10)
    assert total == 2
    assert items[0].id == id2  # newest first
    assert items[1].id == id1


def test_list_pagination():
    s = Storage()
    for i in range(5):
        s.store(_make_msg(f"user{i}@example.com"))
    items, total = s.list(0, 3)
    assert total == 5
    assert len(items) == 3
    items2, _ = s.list(3, 3)
    assert len(items2) == 2


def test_list_past_end():
    s = Storage()
    s.store(_make_msg())
    items, total = s.list(100, 10)
    assert total == 1
    assert items == []


def test_delete_removes_message():
    s = Storage()
    msg_id = s.store(_make_msg())
    assert s.delete(msg_id) is True
    assert s.get(msg_id) is None
    assert s.count() == 0


def test_delete_missing_returns_false():
    s = Storage()
    assert s.delete("no-such-id") is False


def test_delete_all():
    s = Storage()
    s.store(_make_msg())
    s.store(_make_msg())
    s.delete_all()
    assert s.count() == 0
    items, total = s.list(0, 10)
    assert total == 0
    assert items == []


def test_count():
    s = Storage()
    assert s.count() == 0
    s.store(_make_msg())
    assert s.count() == 1
    s.store(_make_msg())
    assert s.count() == 2


def test_path_address():
    p = Path(mailbox="user", domain="example.com")
    assert p.address() == "user@example.com"


def test_to_dict_keys():
    s = Storage()
    msg_id = s.store(_make_msg())
    d = s.get(msg_id).to_dict()
    for key in ("ID", "From", "To", "Content", "Created", "Raw"):
        assert key in d
