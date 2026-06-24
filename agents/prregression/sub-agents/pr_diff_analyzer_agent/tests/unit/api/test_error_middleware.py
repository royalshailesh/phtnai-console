"""Tests for ErrorHandlerMiddleware exception handling."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.middleware import ErrorHandlerMiddleware


def _create_error_app():
    app = FastAPI()
    app.add_middleware(ErrorHandlerMiddleware)

    @app.get("/boom")
    async def boom():
        raise RuntimeError("kaboom")

    return app


class TestErrorHandlerMiddleware:

    def test_error_middleware_catches_exception(self):
        app = _create_error_app()
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/boom")
        assert resp.status_code == 500
        body = resp.json()
        assert body["error"] == "internal_server_error"
        assert "message" in body
