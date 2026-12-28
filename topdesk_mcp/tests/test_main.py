from unittest.mock import Mock

import pytest


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("TOPDESK_URL", "https://test.topdesk.net")
    monkeypatch.setenv("TOPDESK_USERNAME", "test")
    monkeypatch.setenv("TOPDESK_PASSWORD", "test")
    monkeypatch.delenv("TOPDESK_MCP_HOST", raising=False)
    monkeypatch.delenv("TOPDESK_MCP_PORT", raising=False)
    monkeypatch.delenv("TOPDESK_MCP_TRANSPORT", raising=False)

    from topdesk_mcp import main

    run = Mock()
    monkeypatch.setattr(main.mcp, "run", run)
    return main, run


@pytest.mark.parametrize("transport", ["streamable-http", "sse"])
def test_http_transports_listen_on_loopback_by_default(server, monkeypatch, transport):
    main, run = server
    monkeypatch.setenv("TOPDESK_MCP_TRANSPORT", transport)

    main.main()

    run.assert_called_once_with(transport=transport, host="127.0.0.1", port=3030)


@pytest.mark.parametrize("transport", ["streamable-http", "sse"])
def test_http_transports_allow_explicit_host_and_port(server, monkeypatch, transport):
    main, run = server
    monkeypatch.setenv("TOPDESK_MCP_TRANSPORT", transport)
    monkeypatch.setenv("TOPDESK_MCP_HOST", "0.0.0.0")
    monkeypatch.setenv("TOPDESK_MCP_PORT", "8080")

    main.main()

    run.assert_called_once_with(transport=transport, host="0.0.0.0", port=8080)


def test_default_transport_remains_stdio(server):
    main, run = server

    main.main()

    run.assert_called_once_with()
