import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Dict, Optional


DEFAULT_LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_LOG_MAX_BYTES = 10 * 1024 * 1024
DEFAULT_LOG_BACKUP_COUNT = 5


def _get_env_value(key: str) -> Optional[str]:
    value = os.getenv(key)
    if value is None:
        return None
    value = value.strip()
    return value or None


def _parse_log_level(level_name: Optional[str]) -> int:
    if not level_name:
        return logging.INFO

    normalized = level_name.strip().upper()
    level = logging.getLevelName(normalized)
    if isinstance(level, int):
        return level
    return logging.INFO


def _parse_int_env(key: str, default: int) -> int:
    value = _get_env_value(key)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def configure_logging() -> Dict[str, Optional[str]]:
    level = _parse_log_level(_get_env_value("LOG_LEVEL") or DEFAULT_LOG_LEVEL)
    log_file = _get_env_value("LOG_FILE")
    max_bytes = _parse_int_env("LOG_MAX_BYTES", DEFAULT_LOG_MAX_BYTES)
    backup_count = _parse_int_env("LOG_BACKUP_COUNT", DEFAULT_LOG_BACKUP_COUNT)

    formatter = logging.Formatter(DEFAULT_LOG_FORMAT)
    handlers = []

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    handlers.append(console_handler)

    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        handlers.append(file_handler)

    root_logger = logging.getLogger()
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)
        handler.close()

    root_logger.setLevel(level)
    for handler in handlers:
        root_logger.addHandler(handler)

    for logger_name in ("vdiagent", "uvicorn", "uvicorn.error", "uvicorn.access"):
        named_logger = logging.getLogger(logger_name)
        named_logger.handlers.clear()
        named_logger.setLevel(level)
        named_logger.propagate = True

    return {
        "level": logging.getLevelName(level),
        "log_file": log_file,
    }
