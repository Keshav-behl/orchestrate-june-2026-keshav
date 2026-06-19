from __future__ import annotations

import json
import logging
import os
import sys
import time
from pathlib import Path


LOG_DIR = Path(os.environ.get("LOG_DIR", "logs"))
LOG_DIR.mkdir(parents=True, exist_ok=True)

CHAT_LOG = Path.home() / "hackerrank_orchestrate" / "log.txt"
CHAT_LOG.parent.mkdir(parents=True, exist_ok=True)


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        d = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            d["exc"] = self.formatException(record.exc_info)
        return json.dumps(d)


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.DEBUG)
        h = logging.StreamHandler(sys.stdout)
        h.setFormatter(JSONFormatter())
        logger.addHandler(h)
        fh = logging.FileHandler(LOG_DIR / "pipeline.log")
        fh.setFormatter(JSONFormatter())
        logger.addHandler(fh)
    return logger


def log_to_chat(msg: str) -> None:
    with open(CHAT_LOG, "a") as f:
        f.write(f"[{time.strftime('%Y-%m-%d %Human:%M:%S')}] {msg}\n")
