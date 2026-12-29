import asyncio
import contextlib
import importlib
import json
import pytest
import re
import requests
import threading
from concurrent.futures import ThreadPoolExecutor
from fastmcp import Client
from fastmcp.exceptions import ToolError
from urllib.parse import parse_qs, urlparse
from topdesk_mcp import _topdesk_sdk

UUID = "0a1b2c3d-1111-2222-3333-444455556666"
NUMBER = "I2401-001"
INCIDENT = {"id": UUID, "number": NUMBER, "briefDescription": "Printer is broken"}
INCIDENT_PATHS = [(NUMBER, "/tas/api/incidents/number/" + NUMBER), (UUID, "/tas/api/incidents/id/" + UUID)]
PAGE = [{"id": "1"}, {"id": "2"}]


class FakeTopdesk:
    """
    Stands in for the network: records every request and returns the prepared answers, the last one repeatedly.
    An answer is a status code with a body, or a function that gets the request and returns both.
    """

    def __init__(self):
        self.answers = []
        self.requests = []
        self.urls = []

    def send(self, request):
        body = json.loads(request.body) if request.body else None
        self.requests.append((request.method, urlparse(request.url).path, body))
        self.urls.append(request.url)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        status_code, body = answer(request) if callable(answer) else answer
        response = requests.Response()
        response.status_code = status_code
        response.url = request.url
        response.request = request
        response.headers['Content-Type'] = 'application/json'
        response._content = b"" if body is None else json.dumps(body).encode()
        return response


@pytest.fixture
def topdesk(monkeypatch):
    fake = FakeTopdesk()
    monkeypatch.setattr(requests.adapters.HTTPAdapter, 'send', lambda adapter, request, **kwargs: fake.send(request))
    return fake


@pytest.fixture
def client():
    return _topdesk_sdk.connect("https://test.topdesk.net", "user", "secret")


@pytest.fixture
def call_tool(monkeypatch):
    for name, value in (("URL", "https://test.topdesk.net"), ("USERNAME", "user"), ("PASSWORD", "secret")):
        monkeypatch.setenv("TOPDESK_" + name, value)
    server = importlib.import_module("topdesk_mcp.main")

    def call(name, **arguments):
        async def run():
            async with Client(server.mcp) as mcp_client:
                return (await mcp_client.call_tool(name, arguments)).structured_content
        return asyncio.run(run())
    return call


class TestChanges:
    def test_registered_time_is_sent_in_the_field_of_the_api(self, topdesk, call_tool):
        topdesk.answers = [(200, {"id": UUID})]
        assert call_tool("topdesk_register_timespent_on_incident", incident_id=NUMBER, time_spent=15) == {"id": UUID}
        assert topdesk.requests == [("POST", "/tas/api/incidents/number/{}/timespent".format(NUMBER), {"timeSpent": 15})]

    def test_deleted_action_is_reported_as_success(self, topdesk, call_tool):
        topdesk.answers = [(204, None)]
        assert call_tool("topdesk_delete_incident_action", incident_id=NUMBER, action_id=UUID) == {'result': "Success"}
        assert topdesk.requests == [("DELETE", "/tas/api/incidents/number/{}/actions/{}".format(NUMBER, UUID), None)]

    def test_refused_deletion_is_reported_as_error(self, topdesk, call_tool):
        topdesk.answers = [(403, [{"message": "No permission"}])]
        with pytest.raises(ToolError, match="'topdesk_delete_incident_action': Forbidden"):
            call_tool("topdesk_delete_incident_action", incident_id=NUMBER, action_id=UUID)


class TestUnknownIncident:
    @pytest.mark.parametrize("tool, arguments", [
        ("topdesk_get_incident", {}),
        ("topdesk_get_incident", {'concise': False}),
        ("topdesk_get_complete_incident_overview", {}),
    ])
    def test_error_of_topdesk_is_passed_on(self, topdesk, call_tool, tool, arguments):
        topdesk.answers = [(404, [{"message": "The incident cannot be found"}])]
        result = call_tool(tool, incident_id=NUMBER, **arguments)
        assert "Not Found" in result['error']
        assert result['status_code'] == 404
        assert "The incident cannot be found" in result['details']
        assert topdesk.requests == [("GET", "/tas/api/incidents/number/" + NUMBER, None)]

    @pytest.mark.parametrize("incident, path", INCIDENT_PATHS)
    def test_existing_incident_is_returned(self, topdesk, client, incident, path):
        topdesk.answers = [(200, {**INCIDENT, "optionalFields1": {}, "closedDate": None})]
        assert client.incident.get(incident)['optionalFields1'] == {}
        assert client.incident.get_concise(incident) == INCIDENT
        assert topdesk.requests == [("GET", path, None)] * 2


class TestNoContent:
    @pytest.mark.parametrize("read", [
        lambda c: c.incident.timespent.get(NUMBER),
        lambda c: c.incident.action.get_list(NUMBER),
        lambda c: c.incident.request.get_list(NUMBER),
        lambda c: c.incident.get_progress_trail(NUMBER),
        lambda c: c.incident.escalation_reasons(),
        lambda c: c.incident.deescalation_reasons(),
        lambda c: c.incident.attachments.download_attachments(NUMBER),
        lambda c: c.operator.get_list(query="surName==none"),
        lambda c: c.operator.get_operatorgroups(UUID),
        lambda c: c.person.get_list(query="surName==none"),
    ])
    def test_nothing_found_is_an_empty_list(self, topdesk, client, read):
        topdesk.answers = [(204, None)]
        assert read(client) == []
        assert len(topdesk.requests) == 1

    def test_overview_without_progress_trail_and_attachments(self, topdesk, call_tool):
        topdesk.answers = [(200, INCIDENT), (204, None)]
        overview = call_tool("topdesk_get_complete_incident_overview", incident_id=NUMBER)
        assert overview == {'incident': INCIDENT, 'progress_trail': [], 'attachments': []}

    @pytest.mark.parametrize("write", [
        lambda c: c.incident.action.delete(NUMBER, UUID),
        lambda c: c.incident.unarchive(NUMBER),
        lambda c: c.incident.patch(NUMBER, action="Done"),
        lambda c: c.incident.timespent.register(NUMBER, 5),
    ])
    def test_changes_still_report_success(self, topdesk, client, write):
        topdesk.answers = [(204, None)]
        assert write(client) == "Success"


def connection_lost(request):
    raise requests.ConnectionError("lost")


class TestPages:
    """All entries of a query must arrive, and none of them in the result of another query."""

    @pytest.mark.parametrize("read", [
        lambda c: c.incident.action.get_list(NUMBER),                     # page_size=100
        lambda c: c.operator.get_operatorgroups(UUID),                    # no parameters at all
        lambda c: c.person.get_list(page_size=None, query="surName==a"),  # only other parameters
    ])
    def test_next_page_starts_after_the_received_entries(self, topdesk, client, read):
        topdesk.answers = [(206, PAGE), (206, [{"id": "3"}]), (200, [{"id": "4"}])]
        assert [entry['id'] for entry in read(client)] == ["1", "2", "3", "4"]
        assert [re.findall(r"[?&]start=(\d+)", url) for url in topdesk.urls] == [[], ["2"], ["3"]]

    def test_all_user_requests_despite_the_smaller_pages(self, topdesk, client):
        """The API allows at most 10 user requests per page, but 100 actions."""
        user_requests = [{"id": str(number)} for number in range(25)]

        def answer(request):
            query = parse_qs(urlparse(request.url).query)
            page_size, start = int(query['page_size'][0]), int(query.get('start', ["0"])[0])
            if page_size > 10:
                return 400, {"message": "page_size is too large"}
            return 206 if start + page_size < 25 else 200, user_requests[start:start + page_size]
        topdesk.answers = [answer]
        assert client.incident.request.get_list(NUMBER) == user_requests
        assert len(topdesk.requests) == 3

    @pytest.mark.parametrize("last_answer", [(204, None), (200, []), (206, [])])
    def test_empty_last_page(self, topdesk, client, last_answer):
        topdesk.answers = [(206, PAGE), last_answer, (200, [{"id": "not requested"}])]
        assert client.incident.action.get_list(NUMBER) == PAGE
        assert len(topdesk.requests) == 2

    def test_repeated_page_is_an_error(self, topdesk, client):
        """If TOPdesk ignored 'start', the query would otherwise never end."""
        topdesk.answers = [(206, PAGE), (206, PAGE), (200, [])]
        with pytest.raises(RuntimeError, match="same page"):
            client.incident.action.get_list(NUMBER)

    def test_failed_page_is_reported_instead_of_an_incomplete_list(self, topdesk, client):
        topdesk.answers = [(206, PAGE), (500, {"message": "down"})]
        assert client.incident.action.get_list(NUMBER).startswith("Server Error 500")

    @pytest.mark.parametrize("interruption", [(500, {"message": "down"}), connection_lost])
    @pytest.mark.parametrize("answer, read, result", [
        ((204, None), lambda c: c.person.get_list(), []),
        ((200, [{"id": "3"}]), lambda c: c.person.get_list(), [{"id": "3"}]),
        ((200, {"id": "3"}), lambda c: c.person.get(UUID), {"id": "3"}),
    ])
    def test_interrupted_query_leaves_nothing_behind(self, topdesk, client, interruption, answer, read, result):
        topdesk.answers = [(206, PAGE), interruption, answer]
        with contextlib.suppress(requests.ConnectionError):
            client.person.get_list()
        assert read(client) == result

    def test_two_queries_at_the_same_time(self, topdesk, client):
        """FastMCP runs the tools in threads. Here, both queries have their first page before one gets its second."""
        both_have_their_first_page = threading.Barrier(2, timeout=10)

        def answer(request):
            incident = urlparse(request.url).path.split("/")[-2]
            if "start=" not in request.url:
                return 206, [{"id": incident + "1"}, {"id": incident + "2"}]
            both_have_their_first_page.wait()
            return 200, [{"id": incident + "3"}]
        topdesk.answers = [answer]
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(client.incident.action.get_list, ["A", "B"]))
        assert [[entry['id'] for entry in result] for result in results] == [["A1", "A2", "A3"], ["B1", "B2", "B3"]]
