import asyncio
import importlib.util
import logging
import pytest
from unittest.mock import patch
from fastmcp import Client
from fastmcp.exceptions import ToolError


@pytest.fixture
def server(monkeypatch):
    """A new copy of the server for each test, because the removed tools do not come back."""
    monkeypatch.delenv("ENABLED_TOOLS", raising=False)
    for name, value in (("URL", "https://test.topdesk.net"), ("USERNAME", "user"), ("PASSWORD", "secret")):
        monkeypatch.setenv("TOPDESK_" + name, value)
    spec = importlib.util.find_spec("topdesk_mcp.main")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tool_names(server):
    async def run():
        async with Client(server.mcp) as mcp_client:
            return {tool.name for tool in await mcp_client.list_tools()}
    return asyncio.run(run())


@pytest.mark.parametrize("value", [None, "", " , "])
def test_without_a_list_all_tools_stay(server, monkeypatch, value):
    before = tool_names(server)
    if value is not None:
        monkeypatch.setenv("ENABLED_TOOLS", value)
    server.apply_enabled_tools()
    assert tool_names(server) == before
    assert {"topdesk_get_incident", "topdesk_create_incident"} <= before


def test_only_the_listed_tools_stay(server, monkeypatch):
    monkeypatch.setenv("ENABLED_TOOLS", "topdesk_get_incident, topdesk_get_person ,")
    server.apply_enabled_tools()
    assert tool_names(server) == {"topdesk_get_incident", "topdesk_get_person"}


def test_a_removed_tool_cannot_be_called(server, monkeypatch):
    async def create_incident():
        async with Client(server.mcp) as mcp_client:
            await mcp_client.call_tool("topdesk_create_incident", {'caller_id': "1", 'incident_fields': {}})

    monkeypatch.setenv("ENABLED_TOOLS", "topdesk_get_incident")
    server.apply_enabled_tools()
    with patch.object(server.topdesk_client.incident, 'create') as create, pytest.raises(ToolError, match="Unknown tool"):
        asyncio.run(create_incident())
    create.assert_not_called()


def test_unknown_names_are_logged_and_ignored(server, monkeypatch, caplog):
    monkeypatch.setenv("ENABLED_TOOLS", "topdesk_get_incident,Topdesk_Get_Person,get_operator")
    with caplog.at_level(logging.INFO):
        server.apply_enabled_tools()
    assert tool_names(server) == {"topdesk_get_incident"}
    warnings = [record.getMessage() for record in caplog.records if record.levelno == logging.WARNING]
    assert ["Topdesk_Get_Person" in warnings[0], "get_operator" in warnings[1], len(warnings)] == [True, True, 2]


def test_only_unknown_names_leave_no_tool(server, monkeypatch):
    monkeypatch.setenv("ENABLED_TOOLS", "get_incident")
    server.apply_enabled_tools()
    assert tool_names(server) == set()


class FastMCP2:
    """Lists and removes tools like FastMCP 2, so that this is also tested when FastMCP 3 is installed."""

    def __init__(self, *names):
        self.tools = dict.fromkeys(names)

    async def get_tools(self):
        return dict(self.tools)

    def remove_tool(self, name):
        del self.tools[name]


def test_tools_are_also_selected_with_fastmcp_2(server, monkeypatch):
    monkeypatch.setattr(server, "mcp", FastMCP2("topdesk_get_incident", "topdesk_create_incident"))
    monkeypatch.setenv("ENABLED_TOOLS", "topdesk_get_incident")
    server.apply_enabled_tools()
    assert list(server.mcp.tools) == ["topdesk_get_incident"]


@pytest.mark.parametrize("transport", ["stdio", "streamable-http"])
def test_main_selects_the_tools_before_the_server_starts(server, monkeypatch, transport):
    monkeypatch.setenv("TOPDESK_MCP_TRANSPORT", transport)
    monkeypatch.setenv("ENABLED_TOOLS", "topdesk_get_incident")
    offered = []
    with patch.object(server.mcp, 'run', side_effect=lambda **kwargs: offered.append(tool_names(server))):
        server.main()
    assert offered == [{"topdesk_get_incident"}]
