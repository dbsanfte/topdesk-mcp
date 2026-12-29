import base64
import json
from unittest.mock import Mock, patch
import pytest
from topdesk_mcp import _incident

UUID = "0a1b2c3d-1111-2222-3333-444455556666"
NUMBER = "I2401-001"


@pytest.fixture
def incident_client():
    return _incident.incident("https://test.topdesk.net", "dGVzdDp0ZXN0")


def make_response(status_code=200, body=None, headers=None, content=b""):
    response = Mock()
    response.status_code = status_code
    response.headers = headers if headers is not None else {'Content-Type': 'application/json'}
    response.text = json.dumps(body) if body is not None else ''
    response.json.return_value = body
    response.content = content
    return response


class TestIncidentCore:
    @pytest.mark.parametrize("identifier, expected_path", [
        (UUID, f"/tas/api/incidents/id/{UUID}"),
        (NUMBER, f"/tas/api/incidents/number/{NUMBER}"),
    ])
    def test_get(self, incident_client, identifier, expected_path):
        with patch.object(incident_client.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(incident_client.utils, "handle_topdesk_response", return_value={"number": NUMBER}):
            assert incident_client.get(identifier) == {"number": NUMBER}
            mock_req.assert_called_once_with(expected_path)

    def test_get_concise_filters_and_includes_non_null_optional_fields(self, incident_client):
        full = {
            "id": UUID,
            "number": NUMBER,
            "briefDescription": "Printer jammed",
            "status": "firstLine",
            "extraUnwanted": "drop me",
            "completedDate": "2026-01-01T10:00:00Z",
            "closedDate": None,
            "closureCode": {"name": "Solved"},
            # escalationReason omitted entirely
        }
        with patch.object(incident_client, "get", return_value=full):
            concise = incident_client.get_concise(NUMBER)
        assert concise == {
            "id": UUID,
            "number": NUMBER,
            "briefDescription": "Printer jammed",
            "status": "firstLine",
            "completedDate": "2026-01-01T10:00:00Z",
            "closureCode": {"name": "Solved"},
        }

    @pytest.mark.parametrize("method, endpoint", [
        ("deescalate", "deescalate"),
        ("escalate", "escalate"),
        ("archive", "archive"),
    ])
    @pytest.mark.parametrize("identifier, prefix", [
        (UUID, f"/tas/api/incidents/id/{UUID}"),
        (NUMBER, f"/tas/api/incidents/number/{NUMBER}"),
    ])
    @pytest.mark.parametrize("reason_id, expected_body", [
        ("reason-1", {"id": "reason-1"}),
        (None, None),
    ])
    def test_reason_based_put_endpoints(self, incident_client, method, endpoint, identifier, prefix, reason_id, expected_body):
        with patch.object(incident_client.utils, "put_to_topdesk", return_value="raw") as mock_put, \
             patch.object(incident_client.utils, "handle_topdesk_response", return_value={"ok": True}):
            result = getattr(incident_client, method)(identifier, reason_id=reason_id)
        assert result == {"ok": True}
        mock_put.assert_called_once_with(f"{prefix}/{endpoint}", expected_body)

    @pytest.mark.parametrize("identifier, expected_path", [
        (UUID, f"/tas/api/incidents/id/{UUID}/progresstrail"),
        (NUMBER, f"/tas/api/incidents/number/{NUMBER}/progresstrail"),
    ])
    def test_get_progress_trail(self, incident_client, identifier, expected_path):
        with patch.object(incident_client.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(incident_client.utils, "handle_topdesk_response", return_value=[{"id": "1"}]):
            result = incident_client.get_progress_trail(identifier, inlineimages=True, non_api_attachments_url=True,
                                                        force_images_as_data=True, page_size=25)
        assert result == [{"id": "1"}]
        mock_req.assert_called_once_with(
            expected_path,
            page_size=25,
            extended_uri={"inlineimages": True, "non_api_attachments_url": True, "force_images_as_data": True},
        )

    @pytest.mark.parametrize("identifier, expected_path", [
        (UUID, f"/tas/api/incidents/id/{UUID}"),
        (NUMBER, f"/tas/api/incidents/number/{NUMBER}"),
    ])
    def test_patch(self, incident_client, identifier, expected_path):
        with patch.object(incident_client.utils, "patch_to_topdesk", return_value="raw") as mock_patch, \
             patch.object(incident_client.utils, "handle_topdesk_response", return_value={"patched": True}):
            result = incident_client.patch(identifier, action="hello")
        assert result == {"patched": True}
        mock_patch.assert_called_once_with(expected_path, {"action": "hello"})

    def test_create(self, incident_client):
        with patch.object(incident_client.utils, "post_to_topdesk", return_value="raw") as mock_post, \
             patch.object(incident_client.utils, "handle_topdesk_response", return_value={"number": NUMBER}):
            result = incident_client.create("user@example.com", briefDescription="Help")
        assert result == {"number": NUMBER}
        mock_post.assert_called_once_with(
            "/tas/api/incidents/",
            {"callerLookup": {"email": "user@example.com"}, "briefDescription": "Help"},
        )

    @pytest.mark.parametrize("identifier, expected_path", [
        (UUID, f"/tas/api/incidents/id/{UUID}"),
        (NUMBER, f"/tas/api/incidents/number/{NUMBER}"),
    ])
    def test_update(self, incident_client, identifier, expected_path):
        with patch.object(incident_client.utils, "put_to_topdesk", return_value="raw") as mock_put, \
             patch.object(incident_client.utils, "handle_topdesk_response", return_value={"updated": True}):
            result = incident_client.update(identifier, briefDescription="Updated")
        assert result == {"updated": True}
        mock_put.assert_called_once_with(expected_path, {"briefDescription": "Updated"})

    @pytest.mark.parametrize("identifier, expected_path", [
        (UUID, f"/tas/api/incidents/id/{UUID}/unarchive"),
        (NUMBER, f"/tas/api/incidents/number/{NUMBER}/unarchive"),
    ])
    def test_unarchive(self, incident_client, identifier, expected_path):
        with patch.object(incident_client.utils, "put_to_topdesk", return_value="raw") as mock_put, \
             patch.object(incident_client.utils, "handle_topdesk_response", return_value={"unarchived": True}):
            result = incident_client.unarchive(identifier)
        assert result == {"unarchived": True}
        mock_put.assert_called_once_with(expected_path, None)

    def test_get_images_propagates_error_page(self, incident_client):
        with patch.object(incident_client.utils, "get_page", return_value={"error": "Not Found", "status_code": 404}):
            result = incident_client.get_images(NUMBER)
        assert result == {"error": "Not Found", "status_code": 404}


class TestIncidentSubresources:
    @pytest.mark.parametrize("identifier, prefix", [
        (UUID, f"/tas/api/incidents/id/{UUID}"),
        (NUMBER, f"/tas/api/incidents/number/{NUMBER}"),
    ])
    def test_action_methods(self, incident_client, identifier, prefix):
        action = incident_client.action
        with patch.object(action.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(action.utils, "delete_from_topdesk", return_value="raw") as mock_del, \
             patch.object(action.utils, "handle_topdesk_response", return_value={"ok": True}):
            assert action.get_list(identifier, inlineimages=True, page_size=20) == {"ok": True}
            mock_req.assert_called_with(
                f"{prefix}/actions",
                page_size=20,
                extended_uri={"inlineimages": True, "non_api_attachments_url": False},
            )
            assert action.get(identifier, "act-1", non_api_attachments_url=True) == {"ok": True}
            mock_req.assert_called_with(
                f"{prefix}/actions/act-1",
                page_size=10,
                extended_uri={"inlineimages": False, "non_api_attachments_url": True},
            )
            assert action.delete(identifier, "act-1") == {"ok": True}
            mock_del.assert_called_once_with(f"{prefix}/actions/act-1", None)

    @pytest.mark.parametrize("identifier, prefix", [
        (UUID, f"/tas/api/incidents/id/{UUID}"),
        (NUMBER, f"/tas/api/incidents/number/{NUMBER}"),
    ])
    def test_request_methods(self, incident_client, identifier, prefix):
        req = incident_client.request
        with patch.object(req.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(req.utils, "delete_from_topdesk", return_value="raw") as mock_del, \
             patch.object(req.utils, "handle_topdesk_response", return_value={"ok": True}):
            assert req.get_list(identifier, inlineimages=True, page_size=15) == {"ok": True}
            mock_req.assert_called_with(
                f"{prefix}/requests",
                page_size=15,
                extended_uri={"inlineimages": True, "non_api_attachments_url": False},
            )
            assert req.get(identifier, "req-1") == {"ok": True}
            mock_req.assert_called_with(
                f"{prefix}/actions/req-1",
                page_size=10,
                extended_uri={"inlineimages": False, "non_api_attachments_url": False},
            )
            assert req.delete(identifier, "req-1") == {"ok": True}
            mock_del.assert_called_once_with(f"{prefix}/actions/req-1", None)

    @pytest.mark.parametrize("identifier, prefix", [
        (UUID, f"/tas/api/incidents/id/{UUID}"),
        (NUMBER, f"/tas/api/incidents/number/{NUMBER}"),
    ])
    def test_timespent_methods(self, incident_client, identifier, prefix):
        ts = incident_client.timespent
        with patch.object(ts.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(ts.utils, "post_to_topdesk", return_value="raw") as mock_post, \
             patch.object(ts.utils, "handle_topdesk_response", return_value={"ok": True}):
            assert ts.get(identifier) == {"ok": True}
            mock_req.assert_called_once_with(f"{prefix}/timespent")

            assert ts.register(identifier, 30) == {"ok": True}
            mock_post.assert_called_with(f"{prefix}/timespent", {"timespent": 30})

            assert ts.register(identifier, 45, notes="investigated") == {"ok": True}
            mock_post.assert_called_with(f"{prefix}/timespent", {"notes": "investigated", "timespent": 45})

    def test_attachments_get_list_by_uuid(self, incident_client):
        att = incident_client.attachments
        with patch.object(att.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(att.utils, "handle_topdesk_response", return_value=[]):
            assert att.get_list(UUID, inlineimages=True, page_size=50) == []
        mock_req.assert_called_once_with(
            f"/tas/api/incidents/id/{UUID}/attachments",
            page_size=50,
            extended_uri={"inlineimages": True, "non_api_attachments_url": False},
        )

    def test_attachments_download_attachments_attaches_person(self, incident_client):
        att = incident_client.attachments
        listing = [{"downloadUrl": "/tas/api/incidents/id/1/attachments/a1/download", "person": {"name": "Alice"}}]
        downloaded = {"filename": "a.txt", "base64_data": base64.b64encode(b"hi").decode()}
        with patch.object(att, "_get_all", return_value=listing), \
             patch.object(att.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(att.utils, "handle_topdesk_response", return_value=downloaded):
            result = att.download_attachments(NUMBER)
        mock_req.assert_called_once_with("/tas/api/incidents/id/1/attachments/a1/download")
        assert result == [{"filename": "a.txt", "base64_data": downloaded["base64_data"], "person": {"name": "Alice"}}]

    def test_attachments_download_as_markdown_handles_error(self, incident_client):
        att = incident_client.attachments
        bad_attachment = {"filename": "broken.txt", "base64_data": "!!!not-valid-base64!!!"}
        with patch.object(att, "download_attachments", return_value=[bad_attachment]):
            result = att.download_attachments_as_markdown(NUMBER)
        assert result[0]["content"].startswith("Error processing attachment:")

    def test_attachments_download_attachment_uuid_and_number(self, incident_client):
        att = incident_client.attachments
        with patch.object(att.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(att.utils, "handle_topdesk_response", return_value={"filename": "doc.pdf"}):
            assert att.download_attachment(UUID, "att-1") == {"filename": "doc.pdf"}
        mock_req.assert_called_once_with(f"/tas/api/incidents/id/{UUID}/attachments/att-1/download")

        with pytest.raises(ValueError, match="Incident UUID is required"):
            att.download_attachment(NUMBER, "att-1")


class TestIncidentLookups:
    @pytest.mark.parametrize("method, endpoint", [
        ("durations", "/tas/api/incidents/durations"),
        ("statuses", "/tas/api/incidents/statuses"),
        ("deescalation_reasons", "/tas/api/incidents/deescalation-reasons"),
        ("escalation_reasons", "/tas/api/incidents/escalation-reasons"),
        ("service_windows", "/tas/api/incidents/slas/services"),
        ("call_types", "/tas/api/incidents/call_types"),
        ("closure_codes", "/tas/api/incidents/closure_codes"),
        ("entry_types", "/tas/api/incidents/entry_types"),
        ("categorys", "/tas/api/incidents/categories"),
        ("subcategorys", "/tas/api/incidents/subcategories"),
        ("impacts", "/tas/api/incidents/impacts"),
        ("priorities", "/tas/api/incidents/priorities"),
        ("urgencies", "/tas/api/incidents/urgencies"),
    ])
    def test_lookup_lists(self, incident_client, method, endpoint):
        with patch.object(incident_client.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(incident_client.utils, "handle_topdesk_response", return_value=[{"id": "1", "name": "High"}]):
            result = getattr(incident_client, method)()
        assert result == [{"id": "1", "name": "High"}]
        mock_req.assert_called_once_with(endpoint)

    @pytest.mark.parametrize("lookup_method, list_method", [
        ("get_id_impact", "impacts"),
        ("get_id_priority", "priorities"),
        ("get_id_urgency", "urgencies"),
        ("get_id_entryType", "entry_types"),
        ("get_id_callType", "call_types"),
        ("get_id_duration", "durations"),
    ])
    def test_get_id_lookups_match_and_no_match(self, incident_client, lookup_method, list_method):
        items = [{"id": "id-1", "name": "High Priority"}, {"id": "id-2", "name": "Low"}]
        with patch.object(incident_client, list_method, return_value=items):
            assert getattr(incident_client, lookup_method)("high") == "id-1"
            assert getattr(incident_client, lookup_method)("nonexistent") == []
