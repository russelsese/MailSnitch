# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run the app (in-memory storage, default ports)
python main.py

# Run with SQLite persistence
python main.py --storage=sqlite --storage-path mailsnitch.db

# Run tests
pip install pytest
pytest test_storage.py -v

# Run a single test
pytest test_storage.py::test_store_assigns_id_and_created -v

# Send a test email (Windows)
test_email.bat

# Build Docker image
docker build -t mailsnitch .
```

## Architecture

MailSnitch is a local email capture tool: it accepts any SMTP message without delivering it, stores it, and exposes it via a web UI and REST API.

**Request flow:**

1. Email client → `SMTPServer` (port 1025, aiosmtpd) → `_MailHandler.handle_DATA` parses the raw MIME message → stores a `Message` in `Storage`
2. Browser → FastAPI (port 8025, uvicorn) → `api.py` routes → reads/deletes from the same `Storage` instance → serves `web/index.html` + `web/app.js`

**Key modules:**

- [main.py](main.py) — CLI entry point; wires together `SMTPServer`, `Storage`/`SQLiteStorage`, and the FastAPI app; handles SIGINT/SIGTERM for graceful shutdown
- [smtp_server.py](smtp_server.py) — aiosmtpd wrapper; parses incoming MIME into the internal dataclass tree; includes a Windows-compatible `_Controller` subclass that probes `127.0.0.1` instead of `0.0.0.0`
- [storage.py](storage.py) — dataclass model (`Message`, `Content`, `MIMEBody`, `MIMEPart`, `Path`, `Raw`) plus two store implementations: `Storage` (in-memory, thread-safe RLock) and `SQLiteStorage` (same interface, SQLite-backed, messages serialized as JSON)
- [api.py](api.py) — FastAPI app factory `create_app(store)`; serves the web UI at `/` and `GET/DELETE` endpoints under `/api/v2/messages` and `/api/v2/search`
- [web/app.js](web/app.js) — vanilla JS frontend; polls `/api/v2/messages` every 2 seconds; renders list + detail pane with HTML/plain/raw/headers tabs

**Storage interface** (`Storage` and `SQLiteStorage` share the same methods):
`store(msg)`, `get(id)`, `list(start, limit) → (items, total)`, `delete(id)`, `delete_all()`, `count()`

**API response shape** mirrors the `Message.to_dict()` format with capitalized keys (`ID`, `From`, `To`, `Content`, `Created`, `Raw`).

## Ports

| Service | Default |
|---------|---------|
| SMTP    | 1025    |
| HTTP/UI | 8025    |
