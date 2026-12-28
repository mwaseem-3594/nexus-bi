import logging
import sys


def configure_logging(level: str = "INFO") -> None:
    """
    Configure application-wide console logging.

    Existing root handlers are reused to avoid duplicate handlers
    when the application or test clients initialize repeatedly.
    """

    normalized_level = level.strip().upper()

    numeric_level = getattr(logging, normalized_level, None)

    if (
        normalized_level not in {
            "DEBUG",
            "INFO",
            "WARNING",
            "ERROR",
            "CRITICAL",
        }
        or not isinstance(numeric_level, int)
    ):
        raise ValueError(
            "Unsupported logging level. "
            "Use DEBUG, INFO, WARNING, ERROR, or CRITICAL."
        )

    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Preserve handlers configured by the server or hosting platform.
    if root_logger.handlers:
        return

    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        fmt=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    root_logger.addHandler(handler)
