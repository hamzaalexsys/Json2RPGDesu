"""Regression tests for compiler logging configuration."""

from __future__ import annotations

import logging

from compiler.logging_config import SafeStreamHandler


class _Cp1252StrictStream:
    encoding = "cp1252"

    def __init__(self) -> None:
        self.parts: list[str] = []

    def write(self, text: str) -> None:
        text.encode(self.encoding, errors="strict")
        self.parts.append(text)

    def flush(self) -> None:
        return None


def test_safe_stream_handler_falls_back_for_non_ascii_messages():
    stream = _Cp1252StrictStream()
    handler = SafeStreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(message)s"))

    logger = logging.getLogger("compiler.tests.safe_stream")
    logger.handlers.clear()
    logger.propagate = False
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)

    try:
        logger.info("Entity extraction -> Relationship mapping")
        logger.info("Entity extraction → Relationship mapping")
    finally:
        logger.handlers.clear()

    assert "".join(stream.parts) == (
        "Entity extraction -> Relationship mapping\n"
        "Entity extraction \\u2192 Relationship mapping\n"
    )
