import importlib
from unittest.mock import MagicMock, Mock, patch

import pytest


def _unwrap(tool):
    return getattr(tool, "fn", tool)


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


def test_invalid_transport_raises_value_error(server, monkeypatch):
    main, _ = server
    monkeypatch.setenv("TOPDESK_MCP_TRANSPORT", "websocket")

    with pytest.raises(ValueError, match="Invalid transport type"):
        main.main()


def test_missing_credentials_raises_on_reload(server, monkeypatch):
    main, _ = server
    monkeypatch.delenv("TOPDESK_PASSWORD", raising=False)
    try:
        with pytest.raises(RuntimeError, match="Missing TOPdesk credentials"):
            importlib.reload(main)
    finally:
        monkeypatch.setenv("TOPDESK_PASSWORD", "test")
        importlib.reload(main)


def test_resource_tools_success_and_error(server):
    main, _ = server
    assert "FIQL" in _unwrap(main.topdesk_get_fiql_query_howto)()
    assert len(_unwrap(main.topdesk_get_object_schemas)()) > 0

    with patch("builtins.open", side_effect=OSError("missing")):
        assert "Error reading FIQL query guide: missing" == _unwrap(main.topdesk_get_fiql_query_howto)()
        assert "Error reading object schemas: missing" == _unwrap(main.topdesk_get_object_schemas)()


def test_all_mcp_tools_delegate_to_client(server, monkeypatch):
    main, _ = server
    client = MagicMock()
    monkeypatch.setattr(main, "topdesk_client", client)

    # Incidents
    _unwrap(main.topdesk_get_incident)("I-1", concise=True)
    client.incident.get_concise.assert_called_once_with(incident="I-1")

    _unwrap(main.topdesk_get_incident)("I-1", concise=False)
    client.incident.get.assert_called_once_with(incident="I-1")

    _unwrap(main.topdesk_get_incidents_by_fiql_query)("status==firstLine", fields="number", page_size=10, start=5, sort="callDate:desc")
    client.incident.get_page.assert_called_once_with(query="status==firstLine", fields="number", page_size=10, start=5, sort="callDate:desc")

    _unwrap(main.topdesk_get_incident_user_requests)("I-1")
    client.incident.request.get_list.assert_called_once_with(incident="I-1")

    _unwrap(main.topdesk_create_incident)("caller-1", {"briefDescription": "Down"})
    client.incident.create.assert_called_once_with(caller="caller-1", briefDescription="Down")

    _unwrap(main.topdesk_archive_incident)("I-1")
    client.incident.archive.assert_called_once_with(incident="I-1")

    _unwrap(main.topdesk_unarchive_incident)("I-1")
    client.incident.unarchive.assert_called_once_with(incident="I-1")

    _unwrap(main.topdesk_get_timespent_on_incident)("I-1")
    client.incident.timespent.get.assert_called_once_with(incident="I-1")

    _unwrap(main.topdesk_register_timespent_on_incident)("I-1", 15)
    client.incident.timespent.register.assert_called_once_with(incident="I-1", timespent=15)

    _unwrap(main.topdesk_escalate_incident)("I-1", "esc-1")
    client.incident.escalate.assert_called_once_with(incident="I-1", reason_id="esc-1")

    _unwrap(main.topdesk_get_available_escalation_reasons)()
    client.incident.escalation_reasons.assert_called_once_with()

    _unwrap(main.topdesk_get_available_deescalation_reasons)()
    client.incident.deescalation_reasons.assert_called_once_with()

    _unwrap(main.topdesk_deescalate_incident)("I-1", "deesc-1")
    client.incident.deescalate.assert_called_once_with(incident="I-1", reason_id="deesc-1")

    _unwrap(main.topdesk_get_progress_trail)("I-1", inlineimages=False, force_images_as_data=False)
    client.incident.get_progress_trail.assert_called_once_with(incident="I-1", inlineimages=False, force_images_as_data=False)

    _unwrap(main.topdesk_get_incident_attachments)("I-1", attachment_id="att-1")
    client.incident.attachments.get_files.assert_called_once_with(incident="I-1", attachment_id="att-1")

    _unwrap(main.topdesk_get_incident_attachments_as_markdown)("I-1")
    client.incident.attachments.download_attachments_as_markdown.assert_called_once_with(incident="I-1")

    client.incident.get_concise.return_value = {"number": "I-2"}
    client.incident.get_progress_trail.return_value = [{"id": "pt-1"}]
    client.incident.attachments.download_attachments_as_markdown.return_value = [{"filename": "a.txt"}]
    overview = _unwrap(main.topdesk_get_complete_incident_overview)("I-2")
    assert overview == {"incident": {"number": "I-2"}, "progress_trail": [{"id": "pt-1"}], "attachments": [{"filename": "a.txt"}]}

    _unwrap(main.topdesk_get_incident_images)("I-1", image_id="img.png")
    client.incident.get_images.assert_called_once_with(incident="I-1", image_id="img.png")

    _unwrap(main.topdesk_get_incident_field_values)("statuses", start=2)
    client.incident.get_field_values.assert_called_once_with(field="statuses", start=2)

    # Operators
    _unwrap(main.topdesk_get_operatorgroups_of_operator)("op-1")
    client.operator.get_operatorgroups.assert_called_once_with(operator_id="op-1")

    _unwrap(main.topdesk_get_operator)("op-1")
    client.operator.get.assert_called_once_with(id="op-1")

    _unwrap(main.topdesk_get_operators_by_fiql_query)("surName==Doe")
    client.operator.get_list.assert_called_once_with(query="surName==Doe")

    _unwrap(main.topdesk_get_operatorgroups)(query="groupName=sw=IT", fields="id", page_size=50, start=10)
    client.operatorgroup.get_page.assert_called_once_with(query="groupName=sw=IT", fields="id", page_size=50, start=10)

    _unwrap(main.topdesk_get_operators_of_operatorgroup)("og-1", fields="id", start=5)
    client.operatorgroup.get_operators_page.assert_called_once_with(operatorgroup_id="og-1", fields="id", start=5)

    # Actions
    _unwrap(main.topdesk_add_action_to_incident)("I-1", "<p>Hi</p>")
    client.incident.patch.assert_called_once_with(incident="I-1", action="<p>Hi</p>")

    _unwrap(main.topdesk_get_incident_actions)("I-1")
    client.incident.action.get_list.assert_called_once_with(incident="I-1")

    client.incident.action.delete.return_value = "Success"
    _unwrap(main.topdesk_delete_incident_action)("I-1", "act-1")
    client.incident.action.delete.assert_called_once_with(incident="I-1", actions_id="act-1")

    # Persons
    _unwrap(main.topdesk_get_person_by_query)("surName==Doe")
    client.person.get_list.assert_called_once_with(query="surName==Doe")

    _unwrap(main.topdesk_get_person)("p-1")
    client.person.get.assert_called_once_with(id="p-1")

    _unwrap(main.topdesk_create_person)({"surName": "Doe"})
    client.person.create.assert_called_once_with(surName="Doe")

    _unwrap(main.topdesk_update_person)("p-1", {"surName": "Smith"})
    client.person.update.assert_called_once_with(person="p-1", surName="Smith")

    _unwrap(main.topdesk_archive_person)("p-1", reason_id="r-1")
    client.person.archive.assert_called_once_with(person_id="p-1", reason_id="r-1")

    _unwrap(main.topdesk_unarchive_person)("p-1")
    client.person.unarchive.assert_called_once_with(person_id="p-1")

    _unwrap(main.topdesk_get_persongroups)(query="name=sw=IT", fields="id", page_size=25, start=5)
    client.persongroup.get_page.assert_called_once_with(query="name=sw=IT", fields="id", page_size=25, start=5)

    _unwrap(main.topdesk_get_persons_of_persongroup)("pg-1", fields="id", page_size=25, start=5)
    client.persongroup.get_persons.assert_called_once_with(persongroup_id="pg-1", fields="id", page_size=25, start=5)

    _unwrap(main.topdesk_get_persongroups_of_person)("p-1", fields="id", page_size=25, start=5)
    client.person.get_persongroups.assert_called_once_with(person_id="p-1", fields="id", page_size=25, start=5)

    # Branches & Locations
    _unwrap(main.topdesk_get_branches)(branch_id="b-1")
    client.branch.get_details.assert_called_once_with(branch_id="b-1")

    _unwrap(main.topdesk_get_branches)(query="name=sw=Main", fields="id", start=2)
    client.branch.get_page.assert_called_once_with(query="name=sw=Main", fields="id", start=2)

    _unwrap(main.topdesk_get_locations)(location_id="l-1")
    client.location.get_details.assert_called_once_with(location_id="l-1")

    _unwrap(main.topdesk_get_locations)(query="name=sw=A1", fields="id", start=2)
    client.location.get_page.assert_called_once_with(query="name=sw=A1", fields="id", start=2)

    # Knowledge items
    _unwrap(main.topdesk_search_knowledge_items)(search_text="vpn", query="news==true", fields="title", page_size=10, start=2, language="en", include_archived=False)
    client.knowledge_item.get_page.assert_called_with(search_text="vpn", query="news==true", fields="title", page_size=10, start=2, language="en", archived=False)

    _unwrap(main.topdesk_search_knowledge_items)(include_archived=True)
    client.knowledge_item.get_page.assert_called_with(search_text="", query="", fields="", page_size=20, start=0, language="", archived=None)

    _unwrap(main.topdesk_get_knowledge_item)("KI 1", language="de")
    client.knowledge_item.get.assert_called_once_with(knowledge_item="KI 1", language="de")

    _unwrap(main.topdesk_get_knowledge_item_attachments)("KI 1", attachment_id="att-1")
    client.knowledge_item.get_files.assert_called_once_with(knowledge_item="KI 1", attachment_id="att-1")

    _unwrap(main.topdesk_get_knowledge_item_attachment_as_markdown)("KI 1", attachment_id="att-1", start=10)
    client.knowledge_item.get_attachments_as_markdown.assert_called_once_with(knowledge_item="KI 1", attachment_id="att-1", start=10)

    _unwrap(main.topdesk_get_knowledge_folders)(folder_id="F1", query="q", page_size=10, start=1, language="en")
    client.knowledge_item.get_folders.assert_called_once_with(folder="F1", query="q", page_size=10, start=1, language="en")
