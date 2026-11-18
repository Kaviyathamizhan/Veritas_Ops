import logging
import sys
from typing import Optional


def setup_logging(level: str = "INFO") -> None:
    """Configure root logging with a standardized format."""
    log_format = "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d - %(message)s"
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    logging.basicConfig(
        level=numeric_level,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout)
        ],
        force=True
    )


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """Retrieve a configured logger."""
    return logging.getLogger(name or "veritasops")
