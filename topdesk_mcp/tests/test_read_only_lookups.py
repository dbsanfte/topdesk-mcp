import asyncio
import base64
import importlib
import json
import pytest
from unittest.mock import Mock, patch
from urllib.parse import urlparse, parse_qs
from topdesk_mcp import _files, _topdesk_sdk, _utils

UUID = "0a1b2c3d-1111-2222-3333-444455556666"
INCIDENTS = "/tas/api/incidents"
KNOWLEDGE_ITEM = "/services/knowledge-base-v1/knowledgeItems/KI%200001"
PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(256))
PDF = b"%PDF-1.4\n" + bytes(range(256))


def make_response(status_code=200, body=None, content=b""):
    response = Mock()
    response.status_code = status_code
    response.headers = {'Content-Type': 'application/json'}
    response.text = json.dumps(body) if body is not None else ''
    response.json.return_value = body
    response.content = content
    return response


def serve(routes):
    """Answers each request by its path and records the requested URLs."""
    def get(url, **kwargs):
        get.urls.append(url)
        return routes[urlparse(url).path]
    get.urls = []
    return patch('topdesk_mcp._utils.requests.get', side_effect=get), get.urls


def dump(content):
    return [block.model_dump(by_alias=True, exclude_none=True) for block in content]


@pytest.fixture
def client():
    return _topdesk_sdk.connect("https://test.topdesk.net", "user", "secret")


class TestGetPage:
    @pytest.fixture
    def utils(self):
        return _utils.utils("https://test.topdesk.net", "dGVzdDp0ZXN0")

    @pytest.mark.parametrize("status, body, more", [
        (200, [{"id": 1}], False),
        (206, [{"id": 1}], True),
        (200, {"item": [{"id": 1}], "next": "more"}, True),
        (200, {"item": [{"id": 1}]}, False),
        (200, {"results": [{"id": 1}]}, False),
    ])
    def test_reads_every_kind_of_list(self, utils, status, body, more):
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(status, body)):
            page = utils.get_page("/list", 'entries', start=4, page_size=1)
        assert page['entries'] == [{"id": 1}]
        assert page['more_available'] is more
        assert page['next_start'] == (5 if more else None)

    def test_no_content_is_an_empty_last_page(self, utils):
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(204)):
            page = utils.get_page("/list", 'entries', page_size=1)
        assert page == {'entries': [], 'count': 0, 'start': 0, 'more_available': False, 'next_start': None}

    def test_error_keeps_topdesk_details(self, utils):
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(400, {"message": "unknown field"})):
            page = utils.get_page("/list", 'entries')
        assert page['status_code'] == 400
        assert "unknown field" in page['details']

    def test_list_without_paging_is_paged_locally(self, utils):
        entries = [{"id": number, "text": "x" * 1000} for number in range(1200)]
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(200, entries)) as mock_get:
            read, start = [], 0
            while start is not None:
                page = utils.get_page("/list", 'entries', start=start)
                assert utils.json_bytes(page) <= utils.PAGE_MAX_BYTES
                read += page['entries']
                start = page['next_start']
        assert read == entries
        assert mock_get.call_count == 3
        assert urlparse(mock_get.call_args[0][0]).query == ""

    def test_says_if_a_list_without_paging_is_incomplete(self, utils):
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(206, [{"id": 1}, {"id": 2}])):
            page = utils.get_page("/list", 'entries', start=1)
        assert page['entries'] == [{"id": 2}]
        assert page['more_available'] is False
        assert "first 2 entries" in page['note']


ACTIVE = "archived==false"


@pytest.mark.parametrize("call, media_type", [
    (lambda c: c.persongroup.get_page(), "collection-person-group-v2"),
    (lambda c: c.persongroup.get_persons(UUID), "collection-person-v2"),
    (lambda c: c.person.get_persongroups(UUID), "collection-person-group-v2"),
    (lambda c: c.knowledge_item.get_files("KI 1"), "kb-attachment-list-v1"),
    (lambda c: c.knowledge_item.get_attachments_as_markdown("KI 1"), "kb-attachment-list-v1"),
])
def test_requests_the_documented_version(client, call, media_type):
    with patch('topdesk_mcp._utils.requests.get', return_value=make_response(200, {})) as mock_get:
        call(client)
    assert mock_get.call_args_list[0].kwargs['headers']['Accept'] == "application/x.topdesk-{}+json".format(media_type)


@pytest.mark.parametrize("call, path, params", [
    (lambda c: c.operatorgroup.get_page(query="groupName=sw=IT", fields="id, groupName", page_size=500, start=100),
     "/tas/api/operatorgroups",
     {'query': ACTIVE + ";(groupName=sw=IT)", 'fields': "id,groupName", 'page_size': "100", 'start': "100"}),
    (lambda c: c.operatorgroup.get_page(),
     "/tas/api/operatorgroups", {'query': ACTIVE, 'fields': "id,groupName", 'page_size': "100", 'start': "0"}),
    (lambda c: c.operatorgroup.get_page(fields="all"),
     "/tas/api/operatorgroups", {'query': ACTIVE, 'page_size': "100", 'start': "0"}),
    (lambda c: c.operatorgroup.get_operators_page(UUID),
     "/tas/api/operators",
     {'query': "{};(operatorGroup.id=={})".format(ACTIVE, UUID), 'fields': "id,dynamicName", 'page_size': "100", 'start': "0"}),
    (lambda c: c.operatorgroup.get_operators_page(UUID, fields="All", start=100),
     "/tas/api/operators",
     {'query': "{};(operatorGroup.id=={})".format(ACTIVE, UUID), 'page_size': "100", 'start': "100"}),
    (lambda c: c.persongroup.get_page(query="archived==true"),
     "/tas/api/persongroups", {'query': "archived==true", 'fields': "all", 'pageSize': "50", 'pageStart': "0"}),
    (lambda c: c.persongroup.get_page(page_size=9999),
     "/tas/api/persongroups", {'query': ACTIVE, 'fields': "all", 'pageSize': "1000", 'pageStart': "0"}),
    (lambda c: c.persongroup.get_persons(UUID.replace("-", ""), fields="id,email", page_size=9999),
     "/tas/api/persongroups/{}/persons".format(UUID),
     {'query': ACTIVE, 'fields': "id,email", 'pageSize': "5000", 'pageStart': "0"}),
    (lambda c: c.person.get_persongroups(UUID, start=50),
     "/tas/api/persons/{}/persongroups".format(UUID),
     {'query': ACTIVE, 'fields': "all", 'pageSize': "50", 'pageStart': "50"}),
    (lambda c: c.branch.get_page(), "/tas/api/branches", {'query': ACTIVE, '$fields': "id,name"}),
    (lambda c: c.branch.get_details(UUID), "/tas/api/branches/id/{}".format(UUID), {}),
    (lambda c: c.location.get_page(query="name=sw=A1", fields="id,capacity"),
     "/tas/api/locations", {'query': ACTIVE + ";(name=sw=A1)", '$fields': "id,capacity"}),
    (lambda c: c.location.get_details(UUID), "/tas/api/locations/id/{}".format(UUID), {}),
    (lambda c: c.incident.get_field_values("call_types"), INCIDENTS + "/call_types", {}),
    (lambda c: c.incident.get_field_values("slas"), INCIDENTS + "/slas", {'page_size': "100"}),
    (lambda c: c.knowledge_item.get_folders(query="parent.id=={}".format(UUID), language="de"),
     "/services/knowledge-base-v1/folders",
     {'query': "{};(parent.id=={})".format(ACTIVE, UUID), 'fields': "parent,title,description,modificationDate",
      'language': "de", 'page_size': "100", 'start': "0"}),
    (lambda c: c.knowledge_item.get_folders(folder="FOLD 1"),
     "/services/knowledge-base-v1/folders/FOLD%201", {'fields': "parent,title,description,modificationDate"}),
])
def test_requests_the_documented_endpoint(client, call, path, params):
    with patch('topdesk_mcp._utils.requests.get', return_value=make_response(200, {})) as mock_get:
        call(client)
    url = urlparse(mock_get.call_args[0][0])
    assert url.path == path
    assert parse_qs(url.query) == {name: [value] for name, value in params.items()}


@pytest.mark.parametrize("call", [
    lambda c: c.branch.get_details("../../incidents"),
    lambda c: c.location.get_details("1"),
    lambda c: c.operatorgroup.get_operators_page("x/../y"),
    lambda c: c.persongroup.get_persons(""),
    lambda c: c.person.get_persongroups("?query=1"),
    lambda c: c.incident.get_field_values("../changes"),
])
def test_rejects_other_paths(client, call):
    with patch('topdesk_mcp._utils.requests.get') as mock_get, pytest.raises(ValueError):
        call(client)
    mock_get.assert_not_called()


class TestFiles:
    @pytest.fixture
    def incident_routes(self):
        download = "{}/id/{}/attachments/".format(INCIDENTS, UUID)
        attachments = [{'id': number, 'fileName': name, 'size': 1, 'downloadUrl': "{}{}/download".format(download, number)}
                       for number, name in (("1", "Scan Büro.pdf"), ("2", "screenshot.png"), ("3", "broken.png"))]
        return {
            INCIDENTS + "/number/I2401-001/attachments": make_response(200, attachments),
            download + "1/download": make_response(content=PDF),
            download + "2/download": make_response(content=PNG),
            download + "3/download": make_response(content=b"no image"),
            INCIDENTS + "/number/I2401-001/images": make_response(200, [{'filename': "a b.png", 'originalFileName': None}]),
            INCIDENTS + "/number/I2401-001/images/a%20b.png": make_response(content=PNG),
        }

    def test_without_id_lists_the_files(self, client, incident_routes):
        patched, urls = serve(incident_routes)
        with patched:
            page = client.incident.attachments.get_files("I2401-001")
        assert [(a['id'], a['name'], a['type']) for a in page['attachments']] == [
            ("1", "Scan Büro.pdf", "application/pdf"), ("2", "screenshot.png", "image/png"), ("3", "broken.png", "image/png")]
        assert 'uri' not in page['attachments'][0]
        assert len(urls) == 1

    def test_file_is_returned_unchanged(self, client, incident_routes):
        patched, urls = serve(incident_routes)
        with patched:
            info, file = dump(client.incident.attachments.get_files("I2401-001", "1"))
        assert json.loads(info['text']) == {
            'name': "Scan Büro.pdf", 'type': "application/pdf", 'size': len(PDF), 'source': "TOPdesk I2401-001"}
        assert str(file['resource']['uri']) == "topdesk:///I2401-001/Scan%20B%C3%BCro.pdf"
        assert file['resource']['mimeType'] == "application/pdf"
        assert base64.b64decode(file['resource']['blob']) == PDF
        assert len(urls) == 2

    def test_image_is_returned_as_image(self, client, incident_routes):
        patched, _ = serve(incident_routes)
        with patched:
            attachment = dump(client.incident.attachments.get_files("I2401-001", "2"))[1]
            pasted = dump(client.incident.get_images("I2401-001", "a b.png"))[1]
        for image in (attachment, pasted):
            assert (image['type'], image['mimeType']) == ("image", "image/png")
            assert base64.b64decode(image['data']) == PNG

    def test_file_that_is_only_named_like_an_image(self, client, incident_routes):
        patched, _ = serve(incident_routes)
        with patched:
            file = dump(client.incident.attachments.get_files("I2401-001", "3"))[1]
        assert file['resource']['mimeType'] == _files.UNKNOWN_TYPE

    def test_downloads_only_files_of_this_incident(self, client, incident_routes):
        patched, urls = serve(incident_routes)
        with patched, pytest.raises(ValueError):
            client.incident.attachments.get_files("I2401-001", "../../other")
        assert len(urls) == 1

    def test_failed_download_is_reported(self, client, incident_routes):
        incident_routes["{}/id/{}/attachments/1/download".format(INCIDENTS, UUID)] = make_response(403, {})
        patched, _ = serve(incident_routes)
        with patched:
            assert client.incident.attachments.get_files("I2401-001", "1")['status_code'] == 403


def small_pdf(text):
    stream = "BT /F1 12 Tf 72 720 Td ({}) Tj ET".format(text)
    objects = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
               "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
               "<</Length {}>>stream\n{}\nendstream".format(len(stream), stream),
               "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    body, offsets = "%PDF-1.4\n", []
    for number, content in enumerate(objects, 1):
        offsets.append(len(body))
        body += "{} 0 obj\n{}\nendobj\n".format(number, content)
    xref = "xref\n0 6\n0000000000 65535 f \n" + "".join("{:010d} 00000 n \n".format(offset) for offset in offsets)
    return "{}{}trailer<</Size 6/Root 1 0 R>>\nstartxref\n{}\n%%EOF".format(body, xref, len(body)).encode()


class TestKnowledgeItemFiles:
    @pytest.fixture
    def routes(self):
        attachments = [{'id': "1", 'filename': "guide.pdf"}, {'id': "2", 'filename': "notes.txt"}]
        return {
            KNOWLEDGE_ITEM + "/attachments": make_response(200, attachments),
            KNOWLEDGE_ITEM + "/attachments/1/download": make_response(content=small_pdf("Restart the service")),
            KNOWLEDGE_ITEM + "/attachments/2/download": make_response(content=b"0123456789" * 10),
            KNOWLEDGE_ITEM + "/images": make_response(200, ["step1.png"]),
            KNOWLEDGE_ITEM + "/images/step1.png/download": make_response(content=PNG),
        }

    def test_lists_attachments_and_inline_images(self, client, routes):
        patched, _ = serve(routes)
        with patched:
            page = client.knowledge_item.get_files("KI 0001")
            image = dump(client.knowledge_item.get_files("KI 0001", "step1.png"))[1]
        assert [file['id'] for file in page['files']] == ["1", "2", "step1.png"]
        assert base64.b64decode(image['data']) == PNG

    def test_reads_text_from_pdf_and_text_files(self, client, routes, monkeypatch):
        monkeypatch.delenv("OPENAI_API_BASE", raising=False)
        monkeypatch.delenv("DOCLING_ADDRESS", raising=False)
        patched, _ = serve(routes)
        with patched:
            pdf, text = client.knowledge_item.get_attachments_as_markdown("KI 0001")['attachments']
        assert "Restart the service" in pdf['text']
        assert text['text'] == "0123456789" * 10
        assert 'uri' not in pdf

    def test_long_text_continues_with_next_start(self, client, routes, monkeypatch):
        monkeypatch.setattr(client.knowledge_item, 'TEXT_MAX_CHARACTERS', 60)
        patched, _ = serve(routes)
        with patched:
            first = client.knowledge_item.get_attachments_as_markdown("KI 0001", "2")['attachments'][0]
            second = client.knowledge_item.get_attachments_as_markdown("KI 0001", "2", first['next_start'])['attachments'][0]
        assert first['text'] + second['text'] == "0123456789" * 10
        assert 'next_start' not in second


class TestServer:
    @pytest.fixture
    def server(self, monkeypatch):
        for name, value in (("URL", "https://test.topdesk.net"), ("USERNAME", "user"), ("PASSWORD", "secret")):
            monkeypatch.setenv("TOPDESK_" + name, value)
        return importlib.import_module("topdesk_mcp.main")

    @staticmethod
    def call(server, name, arguments):
        from fastmcp import Client

        async def run():
            async with Client(server.mcp) as mcp_client:
                return await mcp_client.call_tool(name, arguments)
        return asyncio.run(run())

    def test_file_is_sent_only_once(self, server):
        content = _files.to_mcp_content("a.pdf", PDF, "I2401-001")
        with patch.object(server.topdesk_client.incident.attachments, 'get_files', return_value=content):
            result = self.call(server, "topdesk_get_incident_attachments", {'incident_id': "I2401-001", 'attachment_id': "1"})
        assert base64.b64decode(dump(result.content)[1]['resource']['blob']) == PDF
        assert result.structured_content is None

    def test_list_is_a_structured_result(self, server):
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(200, [{"id": "1", "name": "Main building"}])):
            result = self.call(server, "topdesk_get_branches", {})
        assert result.structured_content['branches'] == [{"id": "1", "name": "Main building"}]
