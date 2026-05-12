import logging
from pathlib import Path

from vdiagent.logging_config import configure_logging


def _reset_root_logger():
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()


def test_configure_logging_creates_rotating_file_handler(monkeypatch, tmp_path):
    log_file = tmp_path / "logs" / "vdiagent.log"
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("LOG_FILE", str(log_file))
    monkeypatch.setenv("LOG_MAX_BYTES", "2048")
    monkeypatch.setenv("LOG_BACKUP_COUNT", "2")

    _reset_root_logger()
    config = configure_logging()

    logger = logging.getLogger("vdiagent.test")
    logger.debug("debug message written to file")

    assert config["level"] == "DEBUG"
    assert config["log_file"] == str(log_file)
    assert log_file.exists()
    assert "debug message written to file" in log_file.read_text(encoding="utf-8")


def test_configure_logging_falls_back_to_info_for_invalid_level(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "not-a-real-level")
    monkeypatch.delenv("LOG_FILE", raising=False)

    _reset_root_logger()
    config = configure_logging()

    root = logging.getLogger()

    assert config["level"] == "INFO"
    assert root.level == logging.INFO
    assert all(
        handler.__class__.__name__ != "RotatingFileHandler"
        for handler in root.handlers
    )
