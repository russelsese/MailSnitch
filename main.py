"""SnitchMail entry point.

Usage:
    python main.py [options]

Options:
    --smtp-host     SMTP listen host  (default: 0.0.0.0)
    --smtp-port     SMTP listen port  (default: 1025)
    --http-host     HTTP listen host  (default: 0.0.0.0)
    --http-port     HTTP listen port  (default: 8025)
    --storage       Storage backend: memory (default) or sqlite
    --storage-path  Path to SQLite database file (default: snitchmail.db)
"""

from __future__ import annotations

import argparse
import logging
import signal
import sys

import uvicorn

from api import create_app
from smtp_server import SMTPServer
from storage import SQLiteStorage, Storage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


def main() -> None:
    parser = argparse.ArgumentParser(description="SnitchMail — email testing tool")
    parser.add_argument("--smtp-host", default="0.0.0.0", help="SMTP listen host")
    parser.add_argument("--smtp-port", type=int, default=1025, help="SMTP listen port")
    parser.add_argument("--http-host", default="0.0.0.0", help="HTTP listen host")
    parser.add_argument("--http-port", type=int, default=8025, help="HTTP listen port")
    parser.add_argument(
        "--storage",
        choices=["memory", "sqlite"],
        default="memory",
        help="Storage backend: memory (default) or sqlite (persists across restarts)",
    )
    parser.add_argument(
        "--storage-path",
        default="snitchmail.db",
        help="Path to the SQLite database file (only used with --storage=sqlite)",
    )
    args = parser.parse_args()

    log = logging.getLogger(__name__)
    if args.storage == "sqlite":
        store = SQLiteStorage(args.storage_path)
        log.info("Using SQLite storage at %s", args.storage_path)
    else:
        store = Storage()
        log.info("Using in-memory storage")

    smtp = SMTPServer(args.smtp_host, args.smtp_port, store)
    smtp.start()

    # Graceful shutdown on SIGINT / SIGTERM
    def _shutdown(signum, frame):
        logging.getLogger(__name__).info("Shutting down SMTP server…")
        smtp.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    app = create_app(store)
    uvicorn.run(app, host=args.http_host, port=args.http_port)


if __name__ == "__main__":
    main()
