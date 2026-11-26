"""Shared fixtures: a real EndurainClient against pytest-httpx, and tool lookup."""

from __future__ import annotations

import json
import re

import pytest

from endurain_mcp.client import EndurainClient
from endurain_mcp.server import create_server

BASE_URL = "http://endurain.test"
API_KEY = "endurain_test_key"
ME = {"id": "u-me", "username": "me"}


def url(path: str) -> re.Pattern:
    """Match an API path with or without a query string."""
    return re.compile(re.escape(f"{BASE_URL}/api/v1{path}") + r"(\?.*)?$")


def params(request) -> dict:
    return dict(request.url.params)


def body(request) -> dict:
    return json.loads(request.content)


@pytest.fixture()
def client():
    c = EndurainClient(base_url=BASE_URL, api_key=API_KEY, job_timeout=5)
    yield c
    c.close()


@pytest.fixture()
def server(client):
    return create_server(client)


@pytest.fixture()
def call(server):
    """Invoke a registered tool's function by name."""

    def _call(tool: str, /, **kwargs):
        return server._tool_manager.get_tool(tool).fn(**kwargs)

    return _call


@pytest.fixture()
def me(httpx_mock):
    httpx_mock.add_response(method="GET", url=url("/profile"), json=ME, is_reusable=True)
    return ME
