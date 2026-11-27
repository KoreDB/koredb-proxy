"""Console and rotating file logging for the Kuzu proxy."""

from copy import deepcopy
import logging
from pathlib import Path

from uvicorn.config import LOGGING_CONFIG


class AccessPathFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, target, version, status = record.args
            record.args = (client, method, str(target).partition("?")[0], version, status)
        return True


def log_config(log_file: Path | None) -> dict:
    config = deepcopy(LOGGING_CONFIG)
    config["filters"] = {"access_path": {"()": AccessPathFilter}}
    config["loggers"]["uvicorn.access"]["filters"] = ["access_path"]
    if log_file is None:
        return config

    log_file = log_file.expanduser().resolve()
    log_file.parent.mkdir(parents=True, exist_ok=True)
    config["formatters"]["file"] = {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}
    config["handlers"]["file"] = {
        "class": "logging.handlers.RotatingFileHandler",
        "formatter": "file",
        "filename": str(log_file),
        "encoding": "utf-8",
        "maxBytes": 5 * 1024 * 1024,
        "backupCount": 3,
    }
    for logger in ("uvicorn", "uvicorn.access"):
        config["loggers"][logger]["handlers"].append("file")
    return config
