import asyncio

import pytest

from app.core.errors import AppError
from app.services.http_connector import execute_http_connector


def _run(config: dict) -> dict:
    return asyncio.run(execute_http_connector(config))


def test_blocks_loopback_address() -> None:
    with pytest.raises(AppError):
        _run({"url": "http://127.0.0.1:8000/health"})


def test_blocks_localhost_hostname() -> None:
    with pytest.raises(AppError):
        _run({"url": "http://localhost:8000/health"})


def test_blocks_private_network() -> None:
    with pytest.raises(AppError):
        _run({"url": "http://10.0.0.5/internal"})


def test_rejects_unsupported_scheme() -> None:
    with pytest.raises(AppError):
        _run({"url": "ftp://example.com/resource"})


def test_rejects_missing_url() -> None:
    with pytest.raises(AppError):
        _run({})
