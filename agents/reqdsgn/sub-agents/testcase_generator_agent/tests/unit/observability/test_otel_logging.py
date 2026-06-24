"""Tests for OTEL logging configuration and utilities."""

import logging
from unittest.mock import patch

import pytest

from src.observability.otel_logging import (
    configure_otel_logging,
    get_logger,
    _SkipBannerFilter,
    _format_log_timestamp,
)


class TestConfigureOtelLogging:

    def test_configure_otel_logging_sets_level(self):
        import src.observability.otel_logging as mod
        original = mod._configured
        mod._configured = False
        try:
            configure_otel_logging(
                agent_name="unit-test",
                log_level="WARNING",
                json_format=False,
            )
            root = logging.getLogger()
            assert root.level == logging.WARNING
            assert len(root.handlers) >= 1
        finally:
            mod._configured = original


class TestGetLogger:

    def test_get_logger_returns_logger(self):
        lg = get_logger("test.module")
        assert isinstance(lg, logging.Logger)
        assert lg.name == "test.module"


class TestSkipBannerFilter:

    def test_blocks_banner_lines(self):
        f = _SkipBannerFilter()
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="=" * 40, args=(), exc_info=None,
        )
        assert f.filter(record) is False

    def test_allows_normal_lines(self):
        f = _SkipBannerFilter()
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="Starting server", args=(), exc_info=None,
        )
        assert f.filter(record) is True


class TestFormatLogTimestamp:

    def test_format_log_timestamp_returns_utc_iso(self):
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="hi", args=(), exc_info=None,
        )
        ts = _format_log_timestamp(record)
        assert ts.endswith("Z")
        assert "T" in ts
