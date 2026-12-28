import logging

import pytest

from backend.app.core.logging_config import configure_logging


@pytest.mark.parametrize(
    "level",
    ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
)
def test_configure_logging_accepts_supported_levels(level):
    root_logger = logging.getLogger()
    previous_level = root_logger.level

    try:
        configure_logging(level)

        assert root_logger.level == getattr(logging, level)

    finally:
        root_logger.setLevel(previous_level)


@pytest.mark.parametrize(
    "level",
    ["INVALID", "", "TRACE", "123"],
)
def test_configure_logging_rejects_unsupported_levels(level):
    with pytest.raises(ValueError, match="Unsupported logging level"):
        configure_logging(level)


def test_configure_logging_does_not_add_duplicate_handlers():
    root_logger = logging.getLogger()

    previous_level = root_logger.level
    previous_handlers = list(root_logger.handlers)

    try:
        configure_logging("INFO")
        handler_count = len(root_logger.handlers)

        configure_logging("INFO")

        assert len(root_logger.handlers) == handler_count

    finally:
        for handler in list(root_logger.handlers):
            if handler not in previous_handlers:
                root_logger.removeHandler(handler)
                handler.close()

        root_logger.setLevel(previous_level)

def test_configure_logging_preserves_existing_handler_formatter():
    root_logger = logging.getLogger()

    previous_level = root_logger.level
    previous_handlers = list(root_logger.handlers)

    handler = logging.StreamHandler()
    formatter = logging.Formatter("CUSTOM: %(message)s")
    handler.setFormatter(formatter)

    try:
        root_logger.handlers = [handler]

        configure_logging("INFO")

        assert root_logger.handlers == [handler]
        assert handler.formatter is formatter

    finally:
        root_logger.handlers = previous_handlers
        root_logger.setLevel(previous_level)
        handler.close()
