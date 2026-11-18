import logging
from src.utils.logging import get_logger, setup_logging


def test_setup_logging():
    setup_logging(level="DEBUG")
    root_logger = logging.getLogger()
    assert root_logger.level == logging.DEBUG


def test_get_logger():
    logger = get_logger("test_module")
    assert logger.name == "test_module"
