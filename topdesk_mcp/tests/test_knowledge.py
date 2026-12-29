import json
import pytest
from unittest.mock import Mock, patch
from urllib.parse import urlparse, parse_qs
from topdesk_mcp import _knowledge


def make_response(status_code, body=None):
    response = Mock()
    response.status_code = status_code
    response.headers = {'Content-Type': 'application/json'}
    response.text = json.dumps(body) if body is not None else ''
    response.json.return_value = body
    return response


def make_item(number, title, keywords=""):
    return {"id": number, "number": number,
            "translation": {"content": {"title": title, "description": "", "keywords": keywords}}}


def requested_params(url):
    return parse_qs(urlparse(url).query)


class TestKnowledgeItemGetPage:
    @pytest.fixture
    def knowledge_item(self):
        return _knowledge.knowledge_item("https://test.topdesk.net", "dGVzdDp0ZXN0")

    def test_requests_one_compact_page(self, knowledge_item):
        response = make_response(200, {"item": [make_item("KI 0001", "VPN")], "next": "more"})
        with patch('topdesk_mcp._utils.requests.get', return_value=response) as mock_get:
            result = knowledge_item.get_page(page_size=1, start=4)
        params = requested_params(mock_get.call_args[0][0])
        assert urlparse(mock_get.call_args[0][0]).path == _knowledge.knowledge_item.BASE_URI
        assert params['fields'] == [_knowledge.knowledge_item.PAGE_DEFAULT_FIELDS]
        assert params['query'] == ["archived==false"]
        assert params['page_size'] == ["1"]
        assert result['count'] == 1
        assert result['more_available'] is True
        assert result['next_start'] == 5

    def test_default_fields_exclude_fields_the_api_rejects(self):
        for fields in (_knowledge.knowledge_item.PAGE_DEFAULT_FIELDS, _knowledge.knowledge_item.ITEM_FIELDS):
            assert not {"id", "number", "archived"} & set(fields.split(","))

    def test_no_content_is_an_empty_last_page(self, knowledge_item):
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(204)):
            result = knowledge_item.get_page(archived=None)
        assert result['knowledge_items'] == []
        assert result['more_available'] is False
        assert result['next_start'] is None

    def test_text_search_scans_all_pages_and_filters_locally(self, knowledge_item):
        pages = [
            make_response(200, {"item": [make_item("KI 1", "VPN einrichten"), make_item("KI 2", "Drucker")], "next": "more"}),
            make_response(200, {"item": [make_item("KI 3", "Outlook", keywords="vpn,mac")]}),
        ]
        with patch('topdesk_mcp._utils.requests.get', side_effect=pages) as mock_get:
            result = knowledge_item.get_page(search_text="vpn", page_size=1)
            second = knowledge_item.get_page(search_text="vpn", page_size=1, start=1)
        assert mock_get.call_count == 2  # the second call is served from the cache
        params = requested_params(mock_get.call_args_list[0][0][0])
        assert params['fields'] == ["title,description,status,modificationDate,keywords"]
        assert params['page_size'] == [str(_knowledge.knowledge_item.SCAN_PAGE_SIZE)]
        assert [i['number'] for i in result['knowledge_items']] == ["KI 1"]
        assert result['total_matches'] == 2
        assert result['next_start'] == 1
        assert [i['number'] for i in second['knowledge_items']] == ["KI 3"]
        assert second['more_available'] is False

    def test_text_search_requires_all_words(self, knowledge_item):
        response = make_response(200, {"item": [make_item("KI 1", "VPN Mac"), make_item("KI 2", "VPN Windows")]})
        with patch('topdesk_mcp._utils.requests.get', return_value=response):
            result = knowledge_item.get_page(search_text="mac VPN")
        assert [i['number'] for i in result['knowledge_items']] == ["KI 1"]

    def test_error_keeps_topdesk_details(self, knowledge_item):
        body = {"errors": [{"errorCode": "field_invalid"}]}
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(400, body)):
            result = knowledge_item.get_page()
        assert result['status_code'] == 400
        assert "field_invalid" in result['details']


class TestKnowledgeItemGet:
    @pytest.fixture
    def knowledge_item(self):
        return _knowledge.knowledge_item("https://test.topdesk.net", "dGVzdDp0ZXN0")

    def test_get_by_number_quotes_the_path(self, knowledge_item):
        item = make_item("KI 0908", "Outlook")
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(200, item)) as mock_get:
            result = knowledge_item.get(" KI 0908 ", language="en")
        url = mock_get.call_args[0][0]
        assert urlparse(url).path == _knowledge.knowledge_item.BASE_URI + "/KI%200908"
        assert requested_params(url)['language'] == ["en"]
        assert result == item

    def test_get_error_is_a_dict(self, knowledge_item):
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(404, {"errors": []})):
            result = knowledge_item.get("KI 9999")
        assert result['status_code'] == 404

    def test_get_without_language(self, knowledge_item):
        item = make_item("KI 0908", "Outlook")
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(200, item)) as mock_get:
            result = knowledge_item.get("KI 0908")
        assert 'language' not in requested_params(mock_get.call_args[0][0])
        assert result == item

    def test_get_page_with_query_language_and_list_responses(self, knowledge_item):
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(206, [make_item("KI 1", "A")])) as mock_get:
            result = knowledge_item.get_page(query="news==true", language="de")
        params = requested_params(mock_get.call_args[0][0])
        assert params['query'] == ["archived==false;(news==true)"]
        assert params['language'] == ["de"]
        assert result['more_available'] is True

        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(200, [make_item("KI 1", "A")])):
            result_last = knowledge_item.get_page()
        assert result_last['more_available'] is False

    def test_text_search_error_and_empty_batch(self, knowledge_item):
        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(500, {"error": "boom"})):
            result = knowledge_item.get_page(search_text="vpn")
        assert result['status_code'] == 500

        with patch('topdesk_mcp._utils.requests.get', return_value=make_response(200, {"item": [], "next": "still-more"})):
            empty = knowledge_item.get_page(search_text="vpn")
        assert empty['knowledge_items'] == []
        assert empty['total_matches'] == 0

    def test_files_and_markdown_error_and_edge_cases(self, knowledge_item):
        with patch.object(knowledge_item.utils, "get_page", return_value={"error": "Forbidden", "status_code": 403}):
            assert knowledge_item.get_files("KI 1") == {"error": "Forbidden", "status_code": 403}
            assert knowledge_item.get_attachments_as_markdown("KI 1") == {"error": "Forbidden", "status_code": 403}

        with patch.object(knowledge_item, "_attachments", return_value=[]), \
             patch.object(knowledge_item.utils, "get_page", return_value={"error": "Images error", "status_code": 500}):
            assert knowledge_item.get_files("KI 1") == {"error": "Images error", "status_code": 500}

        attachments = [{"id": "att-1", "name": "doc.pdf", "type": "application/pdf", "uri": "/dl/1"}]
        with patch.object(knowledge_item, "_attachments", return_value=list(attachments)):
            with pytest.raises(ValueError, match="no attachment with this id"):
                knowledge_item.get_attachments_as_markdown("KI 1", attachment_id="missing")

        with patch.object(knowledge_item, "_attachments", return_value=[dict(attachments[0])]), \
             patch.object(knowledge_item.utils, "request_topdesk", return_value=make_response(404, {"error": "missing"})):
            result = knowledge_item.get_attachments_as_markdown("KI 1", attachment_id="att-1")
        assert result['attachments'][0]['status_code'] == 404

        ok_resp = make_response(200)
        ok_resp.content = b""
        with patch.object(knowledge_item, "_attachments", return_value=[dict(attachments[0])]), \
             patch.object(knowledge_item.utils, "request_topdesk", return_value=ok_resp), \
             patch.object(knowledge_item.utils, "extract_text", return_value={"extracted_text": ""}):
            result = knowledge_item.get_attachments_as_markdown("KI 1", attachment_id="att-1")
        assert "No text found" in result['attachments'][0]['note']


class TestFileTypeDetection:
    @pytest.mark.parametrize("data, expected", [
        (b"\x89PNG\r\n\x1a\nrest", "image/png"),
        (b"\xff\xd8\xff\xe0jpeg", "image/jpeg"),
        (b"GIF87adata", "image/gif"),
        (b"GIF89adata", "image/gif"),
        (b"RIFF\x00\x00\x00\x00WEBPdata", "image/webp"),
        (b"RIFF\x00\x00\x00\x00WAVEdata", None),
        (b"%PDF-1.7\n", "application/pdf"),
        (b"plain text", None),
    ])
    def test_type_from_content(self, data, expected):
        from topdesk_mcp import _files
        assert _files.type_from_content(data) == expected

    def test_type_from_name(self):
        from topdesk_mcp import _files
        assert _files.type_from_name("Report.PDF") == "application/pdf"
        assert _files.type_from_name("archive.unknown") == _files.UNKNOWN_TYPE
        assert _files.type_from_name(None) == _files.UNKNOWN_TYPE
