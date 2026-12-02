"""JSON logging: one object per line on stdout (ARCHITECTURE.md §2.2)."""

import json
import logging
import sys
from datetime import UTC, datetime

SERVICE_NAME = "data-generator"

_LEVELS = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warn": logging.WARNING,
    "warning": logging.WARNING,
    "error": logging.ERROR,
}


class JsonFormatter(logging.Formatter):
    """Formats a log record as {"ts", "level", "service", "msg", ...fields}.

    Extra fields are passed as logger.info("msg", extra={"fields": {...}}).
    """

    def format(self, record: logging.LogRecord) -> str:
        level = record.levelname.lower()
        entry = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": "warn" if level == "warning" else level,
            "service": SERVICE_NAME,
            "msg": record.getMessage(),
        }
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["error"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def setup_logging(level: str) -> None:
    """Send every logger through the JSON formatter."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(_LEVELS.get(level.lower(), logging.INFO))


def mask_email(email: str) -> str:
    """gen-1a2b@example.com → g***@example.com (same rule as notification-svc)."""
    local, sep, domain = email.partition("@")
    if not sep or not local:
        return "***"
    return f"{local[0]}***@{domain}"
