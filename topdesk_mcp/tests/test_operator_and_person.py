from unittest.mock import patch
import pytest
from topdesk_mcp import _operator, _person, _topdesk_sdk


@pytest.fixture
def operator_client():
    return _operator.operator("https://test.topdesk.net", "dGVzdDp0ZXN0")


@pytest.fixture
def person_client():
    return _person.person("https://test.topdesk.net", "dGVzdDp0ZXN0")


@pytest.fixture
def sdk_client():
    return _topdesk_sdk.connect("https://test.topdesk.net", "user", "secret")


class TestOperator:
    def test_get_and_list(self, operator_client):
        with patch.object(operator_client.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(operator_client.utils, "handle_topdesk_response", return_value=[{"id": "op-1"}]):
            assert operator_client.get_list(archived=True, page_size=25, query="surName==Doe") == [{"id": "op-1"}]
            mock_req.assert_called_with("/tas/api/operators", True, 25, "surName==Doe")

            assert operator_client.get("op-1") == [{"id": "op-1"}]
            mock_req.assert_called_with("/tas/api/operators/id/op-1")

            assert operator_client.get_operatorgroups("op-1") == [{"id": "op-1"}]
            mock_req.assert_called_with("/tas/api/operators/id/op-1/operatorgroups")

            assert operator_client.get_permissiongroups("op-1") == [{"id": "op-1"}]
            mock_req.assert_called_with("/tas/api/operators/id/op-1/permissiongroups")

    def test_link_and_unlink_groups(self, operator_client):
        with patch.object(operator_client.utils, "post_to_topdesk", return_value="raw") as mock_post, \
             patch.object(operator_client.utils, "delete_from_topdesk", return_value="raw") as mock_del, \
             patch.object(operator_client.utils, "handle_topdesk_response", return_value="Success"):
            assert operator_client.link_permissiongroups("op-1", ["p1", "p2"]) == "Success"
            mock_post.assert_called_with("/tas/api/operators/id/op-1/permissiongroups", [{"id": "p1"}, {"id": "p2"}])

            assert operator_client.unlink_permissiongroups("op-1", ["p1"]) == "Success"
            mock_del.assert_called_with("/tas/api/operators/id/op-1/permissiongroups", [{"id": "p1"}])

            assert operator_client.link_operetorgroups("op-1", ["g1"]) == "Success"
            mock_post.assert_called_with("/tas/api/operators/id/op-1/operatorgroups", [{"id": "g1"}])

            assert operator_client.unlink_operetorgroups("op-1", ["g1"]) == "Success"
            mock_del.assert_called_with("/tas/api/operators/id/op-1/operatorgroups", [{"id": "g1"}])

    def test_get_id_operator(self, operator_client):
        operators = [{"id": "op-1", "dynamicName": "Alice Smith"}, {"id": "op-2", "dynamicName": "Bob Jones"}]
        with patch.object(operator_client, "get_list", return_value=operators):
            assert operator_client.get_id_operator("alice") == "op-1"
            assert operator_client.get_id_operator("charlie") == []

    def test_create_update_archive_unarchive(self, operator_client):
        with patch.object(operator_client.utils, "post_to_topdesk", return_value="raw") as mock_post, \
             patch.object(operator_client.utils, "put_to_topdesk", return_value="raw") as mock_put, \
             patch.object(operator_client.utils, "handle_topdesk_response", return_value={"id": "op-1"}):
            assert operator_client.create("Smith", firstName="Alice") == {"id": "op-1"}
            mock_post.assert_called_once_with("/tas/api/operators", {"firstName": "Alice", "surName": "Smith"})

            assert operator_client.update("op-1", firstName="Alicia") == {"id": "op-1"}
            mock_put.assert_called_with("/tas/api/operators/id/op-1", {"firstName": "Alicia"})

            assert operator_client.archive("op-1", reason_id="r-1") == {"id": "op-1"}
            mock_put.assert_called_with("/tas/api/operators/id/op-1/archive", {"id": "r-1"})

            assert operator_client.archive("op-1") == {"id": "op-1"}
            mock_put.assert_called_with("/tas/api/operators/id/op-1/archive", None)

            assert operator_client.unarchive("op-1") == {"id": "op-1"}
            mock_put.assert_called_with("/tas/api/operators/id/op-1/unarchive", None)

    def test_filters(self, operator_client):
        filters = operator_client.filters
        with patch.object(filters.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(filters.utils, "post_to_topdesk", return_value="raw") as mock_post, \
             patch.object(filters.utils, "delete_from_topdesk", return_value="raw") as mock_del, \
             patch.object(filters.utils, "handle_topdesk_response", return_value={"ok": True}):
            assert filters.get_branch_list() == {"ok": True}
            mock_req.assert_called_with("/tas/api/operators/filters/branch")

            assert filters.get_category_list() == {"ok": True}
            mock_req.assert_called_with("/tas/api/operators/filters/category")

            assert filters.get_operator_list() == {"ok": True}
            mock_req.assert_called_with("/tas/api/operators/filters/operator")

            assert filters.branch_of_operetor("op-1") == {"ok": True}
            mock_req.assert_called_with("/tas/api/operators/id/op-1/filters/branch")

            assert filters.category_of_operetor("op-1") == {"ok": True}
            mock_req.assert_called_with("/tas/api/operators/id/op-1/filters/category")

            assert filters.operator_of_operetor("op-1") == {"ok": True}
            mock_req.assert_called_with("/tas/api/operators/id/op-1/filters/operator")

            assert filters.link_branch("op-1", ["b1"]) == {"ok": True}
            mock_post.assert_called_with("/tas/api/operators/id/op-1/filters/branch", [{"id": "b1"}])

            assert filters.link_category("op-1", ["c1"]) == {"ok": True}
            mock_post.assert_called_with("/tas/api/operators/id/op-1/filters/category", [{"id": "c1"}])

            assert filters.link_operetor("op-1", ["o1"]) == {"ok": True}
            mock_post.assert_called_with("/tas/api/operators/id/op-1/filters/operator", [{"id": "o1"}])

            assert filters.unlink_branch("op-1", ["b1"]) == {"ok": True}
            mock_del.assert_called_with("/tas/api/operators/id/op-1/filters/branch", [{"id": "b1"}])

            assert filters.unlink_category("op-1", ["c1"]) == {"ok": True}
            mock_del.assert_called_with("/tas/api/operators/id/op-1/filters/category", [{"id": "c1"}])

            assert filters.unlink_operetor("op-1", ["o1"]) == {"ok": True}
            mock_del.assert_called_with("/tas/api/operators/id/op-1/filters/operator", [{"id": "o1"}])


class TestPerson:
    def test_person_crud_and_subresources(self, person_client):
        with patch.object(person_client.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(person_client.utils, "post_to_topdesk", return_value="raw") as mock_post, \
             patch.object(person_client.utils, "put_to_topdesk", return_value="raw") as mock_put, \
             patch.object(person_client.utils, "handle_topdesk_response", return_value={"id": "p-1"}):
            assert person_client.get("p-1") == {"id": "p-1"}
            mock_req.assert_called_with("/tas/api/persons/id/p-1")

            assert person_client.get_list(archived=True, page_size=50, query="surName==Doe") == {"id": "p-1"}
            mock_req.assert_called_with("/tas/api/persons/", True, 50, "surName==Doe")

            assert person_client.create(surName="Doe") == {"id": "p-1"}
            mock_post.assert_called_once_with("/tas/api/persons", {"surName": "Doe"})

            assert person_client.update("p-1", surName="Smith") == {"id": "p-1"}
            mock_put.assert_called_with("/tas/api/persons/id/p-1", {"surName": "Smith"})

            assert person_client.archive("p-1", reason_id="r-1") == {"id": "p-1"}
            mock_put.assert_called_with("/tas/api/persons/id/p-1/archive", {"id": "r-1"})

            assert person_client.archive("p-1") == {"id": "p-1"}
            mock_put.assert_called_with("/tas/api/persons/id/p-1/archive", None)

            assert person_client.unarchive("p-1") == {"id": "p-1"}
            mock_put.assert_called_with("/tas/api/persons/id/p-1/unarchive", None)

        with patch.object(person_client.contract.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(person_client.contract.utils, "put_to_topdesk", return_value="raw") as mock_put, \
             patch.object(person_client.contract.utils, "handle_topdesk_response", return_value={"contract": True}):
            assert person_client.contract.get("p-1") == {"contract": True}
            mock_req.assert_called_once_with("/tas/api/persons/id/p-1/contract")

            assert person_client.contract.update("p-1", jobTitle="Engineer") == {"contract": True}
            mock_put.assert_called_once_with("/tas/api/persons/id/p-1/contract", {"jobTitle": "Engineer"})

        with patch.object(person_client.private_details.utils, "request_topdesk", return_value="raw") as mock_req, \
             patch.object(person_client.private_details.utils, "put_to_topdesk", return_value="raw") as mock_put, \
             patch.object(person_client.private_details.utils, "handle_topdesk_response", return_value={"private": True}):
            assert person_client.private_details.get("p-1") == {"private": True}
            mock_req.assert_called_once_with("/tas/api/persons/id/p-1/privateDetails")

            assert person_client.private_details.update("p-1", privatePhone="123") == {"private": True}
            mock_put.assert_called_once_with("/tas/api/persons/id/p-1/privateDetails", {"privatePhone": "123"})


class TestSdkAdditional:
    def test_operatorgroup_archive_without_reason_and_get_id_no_match(self, sdk_client):
        og = sdk_client.operatorgroup
        with patch.object(og.utils, "put_to_topdesk", return_value="raw") as mock_put, \
             patch.object(og.utils, "handle_topdesk_response", return_value={"status": "archived"}):
            assert og.archive("og-1") == {"status": "archived"}
            mock_put.assert_called_once_with("/tas/api/operatorgroups/id/og-1/archive", None)

        with patch.object(og, "get_list", return_value=[{"id": "1", "groupName": "Service Desk"}]):
            assert og.get_id_operatorgroup("Networking") == []

    def test_branch_create_and_update(self, sdk_client):
        branch = sdk_client.branch
        with patch.object(branch.utils, "post_to_topdesk", return_value="raw") as mock_post, \
             patch.object(branch.utils, "put_to_topdesk", return_value="raw") as mock_put, \
             patch.object(branch.utils, "handle_topdesk_response", return_value={"id": "b-1"}):
            assert branch.create("HQ", specification="Main") == {"id": "b-1"}
            mock_post.assert_called_once_with("/tas/api/branches", {"specification": "Main", "name": "HQ"})

            assert branch.update("b-1", name="HQ West") == {"id": "b-1"}
            mock_put.assert_called_once_with("/tas/api/branches/id/b-1", {"name": "HQ West"})
