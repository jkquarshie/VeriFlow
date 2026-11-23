#!/usr/bin/env python3
"""
veriflow_log.py — Structured JSON & Console Logging Module for VeriFlow.
"""

import datetime
import json
import logging
import os
import sys
from pathlib import Path

LOG_DIR = Path("logs/runs")
LOG_DIR.mkdir(parents=True, exist_ok=True)

class JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON objects."""
    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": datetime.datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "module": record.module,
            "message": record.getMessage()
        }
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_obj)

def get_logger(name: str = "veriflow") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)

    # Console Handler (clean human readable)
    c_handler = logging.StreamHandler(sys.stdout)
    c_handler.setLevel(logging.INFO)
    c_format = logging.Formatter("[%(levelname)s] %(message)s")
    c_handler.setFormatter(c_format)
    logger.addHandler(c_handler)

    # File Handler (structured JSON)
    date_str = datetime.datetime.now().strftime("%Y-%m-%d")
    log_file = LOG_DIR / f"veriflow_{date_str}.jsonl"
    f_handler = logging.FileHandler(log_file, encoding="utf-8")
    f_handler.setLevel(logging.INFO)
    f_handler.setFormatter(JsonFormatter())
    logger.addHandler(f_handler)

    return logger
