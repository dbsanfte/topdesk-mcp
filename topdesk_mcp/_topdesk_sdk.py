import re, base64
import logging
from topdesk_mcp import _incident
from topdesk_mcp import _person
from topdesk_mcp import _utils
from topdesk_mcp import _operator
from topdesk_mcp import _knowledge

class connect:
    # Created API-version 3.0.5

    def __init__(self, topdesk_url, topdesk_username, topdesk_password):
        self._topdesk_url = topdesk_url
        self._credpair = (base64.b64encode((topdesk_username + ':' + topdesk_password).encode("utf-8"))).decode("utf-8")
        self._partial_content_container = []
        self.incident = _incident.incident(self._topdesk_url, self._credpair)
        self.person = _person.person(self._topdesk_url, self._credpair)
        self.utils = _utils.utils(self._topdesk_url, self._credpair)
        self.department = self._department(self._topdesk_url, self._credpair)
        self.branch = self._branch(self._topdesk_url, self._credpair)
        self.location = self._location(self._topdesk_url, self._credpair)
        self.supplier = self._supplier(self._topdesk_url, self._credpair)
        self.operatorgroup = self._operatorgroup(self._topdesk_url, self._credpair)
        self.persongroup = self._persongroup(self._topdesk_url, self._credpair)
        self.operator = _operator.operator(self._topdesk_url, self._credpair)
        self.knowledge_item = _knowledge.knowledge_item(self._topdesk_url, self._credpair)
        self.budgetholder = self._budgetholder(self._topdesk_url, self._credpair)
        self.operational_activities = self._operational_activities(self._topdesk_url, self._credpair)
        self._logger = logging.getLogger(__name__)
        self._logger.debug("TOPdesk API connect object initialised.")
        self._logger.debug("TOPdesk URL: " + self._topdesk_url)
        self._logger.debug("TOPdesk username: " + topdesk_username)
        self._logger.debug("TOPdesk password: " + topdesk_password)
        self._logger.debug("TOPdesk credpair: " + self._credpair)

    class _operatorgroup:
        
        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API operatorgroup object initialised.")
        
        def get_operators(self, operatorgroup_id):
            return self.utils.handle_topdesk_response(
                self.utils.request_topdesk("/tas/api/operatorgroups/id/{}/operators".format(operatorgroup_id)))

        def get_list(self, archived=False, page_size=100, query=None):
            return self.utils.handle_topdesk_response(
                self.utils.request_topdesk("/tas/api/operatorgroups", archived, page_size, query))

        def get_page(self, query=None, fields=None, page_size=100, start=0):
            """Retrieves a single page of operator groups."""
            return self.utils.get_page("/tas/api/operatorgroups", 'operatorgroups', start, page_size,
                                       query=self.utils.active_only(query), fields=self._fields(fields, "id,groupName"))

        def get_operators_page(self, operatorgroup_id, fields=None, start=0):
            """
            Retrieves a single page of the members of an operator group.

            The endpoint /operatorgroups/id/{id}/operators also returns archived operators, without marking them.
            """
            query = "operatorGroup.id=={}".format(self.utils.require_uuid(operatorgroup_id, "operatorgroup_id"))
            return self.utils.get_page("/tas/api/operators", 'operators', start, page_size=100,
                                       query=self.utils.active_only(query), fields=self._fields(fields, "id,dynamicName"))

        @staticmethod
        def _fields(fields, default):
            """Without 'fields' the API returns all fields. It does not know the value "all"."""
            fields = (fields or "").strip() or default
            return None if fields.lower() == "all" else fields

        def get_id_operatorgroup(self, query):
            result = self.get_list()
            canidates = list()
            for operatorgroup in result:
                if re.match(rf"(.+)?{query}(.+)?", operatorgroup['groupName'], re.IGNORECASE):
                    canidates.append(operatorgroup['id'])
            return self.utils.resolve_lookup_candidates(canidates)

        def create(self, groupName, **kwargs):
            kwargs['groupName'] = groupName
            return self.utils.handle_topdesk_response(self.utils.post_to_topdesk("/tas/api/operatorgroups", (self.utils.add_id_jsonbody(**kwargs))))

        def update(self, operatorgroup_id, **kwargs):
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/operatorgroups/id/{}".format(operatorgroup_id), self.utils.add_id_jsonbody(**kwargs)))

        def archive(self, operatorgroup_id, reason_id=None):
            if reason_id:
                param = {'id': reason_id}
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/operatorgroups/id/{}/archive".format(operatorgroup_id), param))

        def unarchive(self, operatorgroup_id):
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/operatorgroups/id/{}/unarchive".format(operatorgroup_id), None))

    class _persongroup:

        PAGING = {'start_param': 'pageStart', 'page_size_param': 'pageSize'}

        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API persongroup object initialised.")

        def get_page(self, query=None, fields=None, page_size=50, start=0):
            """Retrieves a single page of person groups."""
            # The documentation says 5000, but TOPdesk rejects more than 1000.
            return self.utils.get_page("/tas/api/persongroups", 'persongroups', start, page_size, max_page_size=1000,
                                       query=self.utils.active_only(query), fields=fields or "all",
                                       accept=self.utils.PERSONGROUPS, **self.PAGING)

        def get_persons(self, persongroup_id, fields=None, page_size=50, start=0):
            """Retrieves a single page of the members of a person group."""
            uri = "/tas/api/persongroups/{}/persons".format(self.utils.require_uuid(persongroup_id, "persongroup_id"))
            return self.utils.get_page(uri, 'persons', start, page_size, max_page_size=5000,
                                       query=self.utils.active_only(None), fields=fields or "all",
                                       accept=self.utils.PERSONS, **self.PAGING)

    class _supplier:

        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API supplier object initialised.")

        def get(self, id):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/suppliers/{}".format(id)))

        def get_list(self, archived=False, page_size=100, query=None):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/suppliers", archived, page_size, query)) 

    class _location:

        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API location object initialised.")
        
        def get_list(self, archived=False, page_size=100, query=None):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/locations", archived, page_size, query))

        def get_page(self, query=None, fields=None, start=0):
            """Retrieves locations. The API returns all of them at once, so the result is paged locally."""
            return self.utils.get_page("/tas/api/locations", 'locations', start, query=self.utils.active_only(query),
                                       fields=fields or "id,name,roomNumber,branch", fields_param='$fields')

        def get_details(self, location_id):
            """Retrieves one location with all fields."""
            return self.utils.get_one("/tas/api/locations/id/{}".format(self.utils.require_uuid(location_id, "location_id")))

        def get(self, id):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/locations/id/{}".format(id)))
 
    class _branch:
        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API branch object initialised.")

        def get_list(self, archived=False, page_size=100, query=None):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/branches", archived, page_size, query))

        def get_page(self, query=None, fields=None, start=0):
            """Retrieves branches. The API returns all of them at once, so the result is paged locally."""
            return self.utils.get_page("/tas/api/branches", 'branches', start, query=self.utils.active_only(query),
                                       fields=fields or "id,name", fields_param='$fields')

        def get_details(self, branch_id):
            """Retrieves one branch with all fields."""
            return self.utils.get_one("/tas/api/branches/id/{}".format(self.utils.require_uuid(branch_id, "branch_id")))

        def get(self, id):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/branches/id/{}".format(id)))

        def create(self, name, **kwargs):
            kwargs['name'] = name
            return self.utils.handle_topdesk_response(self.utils.post_to_topdesk("/tas/api/branches", self.utils.add_id_jsonbody(**kwargs)))

        def update(self, branche_id, **kwargs):
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/branches/id/{}".format(branche_id), self.utils.add_id_jsonbody(**kwargs)))
            
    class _operational_activities:
        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API operational_activities object initialised.")

        def get_list(self, **kwargs):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/operationalActivities", extended_uri=kwargs))

        def get(self, id):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/operationalActivities/{}".format(id)))

    class _department:

        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API department object initialised.")

        def get_list(self, archived=False, page_size=100):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/departments", archived, page_size))

        def create(self, name, **kwargs):
            kwargs['name'] = name
            return self.utils.handle_topdesk_response(self.utils.post_to_topdesk("/tas/api/departments", self.utils.add_id_jsonbody(**kwargs)))

    class _budgetholder:

        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API budgetholder object initialised.")

        def get_list(self):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/budgetholders"))

        def create(self, name, **kwargs):
            kwargs['name'] = name
            return self.utils.handle_topdesk_response(self.utils.post_to_topdesk("/tas/api/branches", self.utils.add_id_jsonbody(**kwargs)))

    def get_countries(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/countries"))    

    def get_archiving_reasons(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/archiving-reasons"))

    def get_timespent_reasons(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/timespent-reasons"))

    def get_permissiongroups(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/permissiongroups"))

    def notification(self, title, **kwargs):
        kwargs['title'] = title
        return self.utils.handle_topdesk_response(self.utils.post_to_topdesk("/tas/api/tasknotifications/custom", self.utils.add_id_jsonbody(**kwargs)))
