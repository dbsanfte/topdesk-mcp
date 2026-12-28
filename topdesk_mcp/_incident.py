from topdesk_mcp import _files
from topdesk_mcp import _utils
import re
import logging
import base64
import tempfile
import urllib.parse
from markitdown import MarkItDown

class incident:

    def __init__(self, topdesk_url, credpair):
        self._topdesk_url = topdesk_url
        self._credpair = credpair
        self.utils = _utils.utils(self._topdesk_url, self._credpair)
        self.action = self._action(self._topdesk_url, self._credpair)
        self.request = self._request(self._topdesk_url, self._credpair)
        self.timespent = self._timespent(self._topdesk_url, self._credpair)
        self.attachments = self._attachments(self._topdesk_url, self._credpair)
        self._logger = logging.getLogger(__name__)
        self._logger.debug("Incident class initialized with URL: %s", self._topdesk_url)
        self._logger.debug("Incident class initialized with credentials: %s", self._credpair)

    def get(self, incident):
        if self.utils.is_valid_uuid(incident):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/id/{}".format(incident)))
        else:
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/number/{}".format(incident)))
        
    def get_concise(self, incident):
        """
        Retrieves a concise version of the incident details, including only essential fields.
        
        Args:
            incident: The incident UUID or number
            
        Returns:
            A dictionary containing only the most relevant incident fields
        """
        # Get full incident data
        full_incident = self.get(incident)
        
        # Create concise version with only desired fields
        concise_fields = [
            'id', 'status', 'number', 'request', 'caller', 'briefDescription',
            'category', 'subcategory', 'callType', 'entryType', 'impact',
            'urgency', 'priority', 'duration', 'targetDate', 'operator',
            'operatorGroup', 'processingStatus', 'completed', 'closed',
            'escalationStatus', 'escalationOperator', 'callDate', 'creationDate',
            'modifier', 'modificationDate'
        ]
        
        # Optional fields that should only be included if not null
        optional_fields = {
            'completedDate': None,
            'closedDate': None,
            'closureCode': None,
            'escalationReason': None
        }
        
        concise_incident = {field: full_incident.get(field) for field in concise_fields if field in full_incident}
        
        # Add optional fields only if they have values
        for field, default in optional_fields.items():
            if field in full_incident and full_incident.get(field) != default:
                concise_incident[field] = full_incident.get(field)
        
        return concise_incident

    # Default fields for get_page: enough to identify and triage an incident while
    # keeping a page small (a complete incident is roughly 5-6 KB of JSON).
    PAGE_DEFAULT_FIELDS = ("id,number,briefDescription,status,processingStatus,caller,operator,"
                           "operatorGroup,category,subcategory,callDate,targetDate,closed,closedDate")

    PAGE_MAX_BYTES = _utils.utils.PAGE_MAX_BYTES

    def get_page(self, query=None, fields=None, page_size=50, start=0, sort=None, max_bytes=PAGE_MAX_BYTES):
        """
        Retrieves a single page of incidents. Unlike get_list, it does not follow
        further pages, so the result size stays bounded.

        Args:
            query: Optional FIQL query
            fields: Comma-separated fields to return. Empty = PAGE_DEFAULT_FIELDS,
                "all" = complete incidents
            page_size: Incidents per page (1-500)
            start: Offset of the first incident
            sort: Optional sort order, e.g. "callDate:desc"
            max_bytes: Size budget for the whole result (incidents and envelope)
                as UTF-8 encoded JSON. The page is shortened to stay within it,
                but always contains at least one incident so that paging makes
                progress; a single incident larger than the budget is returned
                on its own.

        Returns:
            A dictionary with 'incidents', 'count', 'start', 'more_available' and
            'next_start' (plus 'note' if the page was shortened), or with 'error'.
        """
        page_size = max(1, min(int(page_size), 500))
        start = max(0, int(start))
        params = {'start': start}
        fields = (fields or "").replace(" ", "")
        if fields.lower() != "all":
            params['fields'] = fields or self.PAGE_DEFAULT_FIELDS
        if sort:
            params['sort'] = sort

        response = self.utils.request_topdesk("/tas/api/incidents/", page_size=page_size, query=query, extended_uri=params)
        if response.status_code == 204:
            incidents = []
        elif response.status_code in (200, 206):
            incidents = response.json()
        else:
            return {'error': self.utils.handle_topdesk_response(response)}

        # 206 Partial Content: TOPdesk has more incidents after this page.
        return self.utils.build_page('incidents', incidents, start, response.status_code == 206, max_bytes)

    def deescalate(self, incident, reason_id=None):
        if reason_id:
            param = {'id': reason_id}
        if self.utils.is_valid_uuid(incident):    
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/incidents/id/{}/deescalate".format(incident), param))
        else:
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/incidents/number/{}/deescalate".format(incident), param))

    def escalate(self, incident, reason_id=None):
        if reason_id:
            param = {'id': reason_id}
        if self.utils.is_valid_uuid(incident):    
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/incidents/id/{}/escalate".format(incident), param))
        else:
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/incidents/number/{}/escalate".format(incident), param))

    def get_progress_trail(self, incident, inlineimages=False, non_api_attachments_url=False, force_images_as_data=False, page_size=100):
        ext_uri= { 'inlineimages': inlineimages, 'non_api_attachments_url': non_api_attachments_url, 'force_images_as_data': force_images_as_data }
        if self.utils.is_valid_uuid(incident):
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/id/{}/progresstrail".format(incident), page_size=page_size, extended_uri=ext_uri))
        else:
            return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/number/{}/progresstrail".format(incident), page_size=page_size, extended_uri=ext_uri))
        
    def patch(self, incident, **kwargs):
        if self.utils.is_valid_uuid(incident):
            return self.utils.handle_topdesk_response(self.utils.patch_to_topdesk("/tas/api/incidents/id/{}".format(incident), self.utils.add_id_jsonbody(**kwargs)))
        else:
            return self.utils.handle_topdesk_response(self.utils.patch_to_topdesk("/tas/api/incidents/number/{}".format(incident), self.utils.add_id_jsonbody(**kwargs)))

    class _action:
        
        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API action object initialised.")

        def get_list(self, incident, inlineimages=False, non_api_attachments_url=False, page_size=100):
            ext_uri= { 'inlineimages': inlineimages, 'non_api_attachments_url': non_api_attachments_url }
            if self.utils.is_valid_uuid(incident):
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/id/{}/actions".format(incident), page_size=page_size, extended_uri=ext_uri))
            else:
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/number/{}/actions".format(incident), page_size=page_size, extended_uri=ext_uri))

        def get(self, incident, actions_id, inlineimages=False, non_api_attachments_url=False):
            ext_uri= { 'inlineimages': inlineimages, 'non_api_attachments_url': non_api_attachments_url }
            if self.utils.is_valid_uuid(incident):
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/id/{}/actions/{}".format(incident, actions_id), page_size=10, extended_uri=ext_uri))
            else:
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/number/{}/actions/{}".format(incident, actions_id), page_size=10, extended_uri=ext_uri))

        def delete(self, incident, actions_id):
            if self.utils.is_valid_uuid(incident):
                return self.utils.handle_topdesk_response(self.utils.delete_from_topdesk("/tas/api/incidents/id/{}/actions/{}".format(incident, actions_id), None))
            else:
                return self.utils.handle_topdesk_response(self.utils.delete_from_topdesk("/tas/api/incidents/number/{}/actions/{}".format(incident, actions_id), None))

    class _request:

        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API request object initialised.")

        def get_list(self, incident, inlineimages=False, non_api_attachments_url=False, page_size=100):
            ext_uri= { 'inlineimages': inlineimages, 'non_api_attachments_url': non_api_attachments_url }
            if self.utils.is_valid_uuid(incident):
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/id/{}/requests".format(incident), page_size=page_size, extended_uri=ext_uri))
            else:
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/number/{}/requests".format(incident), page_size=page_size, extended_uri=ext_uri))

        def get(self, incident, request_id, inlineimages=False, non_api_attachments_url=False):
            ext_uri= { 'inlineimages': inlineimages, 'non_api_attachments_url': non_api_attachments_url }
            if self.utils.is_valid_uuid(incident):
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/id/{}/actions/{}".format(incident, request_id), page_size=10, extended_uri=ext_uri))
            else:
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/number/{}/actions/{}".format(incident, request_id), page_size=10, extended_uri=ext_uri))

        def delete(self, incident, request_id):
            if self.utils.is_valid_uuid(incident):
                return self.utils.handle_topdesk_response(self.utils.delete_from_topdesk("/tas/api/incidents/id/{}/actions/{}".format(incident, request_id), None))
            else:
                return self.utils.handle_topdesk_response(self.utils.delete_from_topdesk("/tas/api/incidents/number/{}/actions/{}".format(incident, request_id), None))

    class _timespent:

        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API timespent object initialised.")

        def get(self, incident):
            if self.utils.is_valid_uuid(incident):    
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/id/{}/timespent".format(incident)))
            else:
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/number/{}/timespent".format(incident)))

        def register(self, incident, timespent, **kwargs):
            param = {}
            if kwargs:
                param = kwargs 
            param['timespent'] =  timespent            
            if self.utils.is_valid_uuid(incident):    
                return self.utils.handle_topdesk_response(self.utils.post_to_topdesk("/tas/api/incidents/id/{}/timespent".format(incident), param))
            else:
                return self.utils.handle_topdesk_response(self.utils.post_to_topdesk("/tas/api/incidents/number/{}/timespent".format(incident), param))

    class _attachments:
        def __init__(self, topdesk_url, credpair):
            self._topdesk_url = topdesk_url
            self._credpair = credpair
            self.utils = _utils.utils(self._topdesk_url, self._credpair)
            self._md = MarkItDown(enable_plugins=True)
            self._logger = logging.getLogger(__name__)
            self._logger.debug("TOPdesk API attachments object initialised.")

        def get_list(self, incident, inlineimages=False, non_api_attachments_url=False, page_size=100):
            ext_uri= { 'inlineimages': inlineimages, 'non_api_attachments_url': non_api_attachments_url }
            if self.utils.is_valid_uuid(incident):
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/id/{}/attachments".format(incident), page_size=page_size, extended_uri=ext_uri))
            else:
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/number/{}/attachments".format(incident), page_size=page_size, extended_uri=ext_uri))

        def _get_all(self, incident):
            attachment_list = self.get_list(incident)
            # 204 No Content (no attachments) is returned as the string "Success"
            if attachment_list == "Success":
                return []
            # Error responses (4xx/5xx) are returned as message strings
            if not isinstance(attachment_list, list):
                raise RuntimeError("Could not retrieve attachments for incident {}: {}".format(incident, attachment_list))
            return attachment_list

        def download_attachments(self, incident):
            attachment_data_list = []
            for attachment in self._get_all(incident):
                attachment_json = self.utils.handle_topdesk_response(self.utils.request_topdesk(attachment['downloadUrl']))
                attachment_json['person']=attachment['person']
                attachment_data_list.append(attachment_json)
            return attachment_data_list

        def download_attachments_as_markdown(self, incident):
            attachment_data_list = self.download_attachments(incident)
            
            for attachment in attachment_data_list:
                try:
                    # Write a temp file, convert it to markdown
                    suffix = ".tmp"
                    try:
                        original_file_extension = attachment['filename'].split('.')[-1]
                        suffix = f".{original_file_extension}"
                    except IndexError:
                        self._logger.warning("Attachment filename does not have an extension, markdown parsing may fail: %s", attachment['filename'])
                    
                    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as file:
                        file.write(base64.b64decode(attachment['base64_data']))
                        # Use the new utility methods for conversion
                        attachment['content'] = self.utils.convert_to_markdown(
                            file.name, 
                            attachment['filename']
                        )
                        del attachment['base64_data']  # Remove base64 data entirely
                        
                except Exception as e:
                    self._logger.error("Error processing attachment: %s", e)
                    attachment['content'] = f"Error processing attachment: {e}"
                    del attachment['base64_data']  # Remove base64 data entirely
            
            return attachment_data_list
        
        def download_attachment(self, incident, attachment_id):
            if self.utils.is_valid_uuid(incident):
                return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/id/{}/attachments/{}/download".format(incident, attachment_id)))
            else:
                raise ValueError("Incident UUID is required to download an attachment. Incident numbers do not work.")

        def get_files(self, incident, attachment_id=None):
            """Lists the attachments, or returns the attachment with this id as MCP content."""
            files = [{
                'id': attachment['id'],
                'name': attachment['fileName'],
                'type': _files.type_from_name(attachment['fileName']),
                'size': attachment.get('size'),
                'description': attachment.get('description'),
                'date': attachment.get('entryDate'),
                'invisibleForCaller': attachment.get('invisibleForCaller'),
                'uri': attachment['downloadUrl'],
            } for attachment in self._get_all(incident)]
            return _files.list_or_download(self.utils, 'attachments', files, attachment_id, incident)

    def get_images(self, incident, image_id=None):
        """Lists the images pasted into the texts of an incident, or returns one of them as MCP content."""
        uri = self.utils.incident_uri(incident) + "/images"
        page = self.utils.get_page(uri, 'images')
        if 'error' in page:
            return page
        files = [{
            'id': image['filename'],
            'name': image.get('originalFileName') or image['filename'],
            'type': _files.type_from_name(image['filename']),
            'size': image.get('fileSize'),
            'date': image.get('entryDate'),
            'invisibleForCaller': image.get('invisibleForCaller'),
            'uri': "{}/{}".format(uri, urllib.parse.quote(image['filename'], safe="")),
        } for image in page['images']]
        return _files.list_or_download(self.utils, 'images', files, image_id, incident)

    # Incident fields with a fixed set of values, by the name of their endpoint
    FIELDS_WITH_VALUES = ("categories", "subcategories", "statuses", "call_types", "entry_types", "impacts",
                          "urgencies", "priorities", "durations", "closure_codes", "slas")

    def get_field_values(self, field, start=0):
        """Lists the values that can be selected in an incident field."""
        if field not in self.FIELDS_WITH_VALUES:
            raise ValueError("field must be one of: {}.".format(", ".join(self.FIELDS_WITH_VALUES)))
        params = {'page_size': 100} if field == "slas" else None
        return self.utils.get_page("/tas/api/incidents/{}".format(field), 'values', start, params=params)

    def durations(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/durations"))

    def statuses(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/statuses"))

    def deescalation_reasons(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/deescalation-reasons"))
    
    def escalation_reasons(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/escalation-reasons"))
    
    def service_windows(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/slas/services"))

    def call_types(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/call_types"))

    def closure_codes(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/closure_codes"))

    def entry_types(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/entry_types"))

    def categorys(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/categories"))

    def subcategorys(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/subcategories"))

    def impacts(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/impacts"))

    def priorities(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/priorities"))

    def urgencies(self):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/urgencies"))

    def get_id_impact(self, query):
        result = self.impacts()
        canidates = list()
        for impact in result:
            if re.match(rf"(.+)?{query}(.+)?", impact['name'], re.IGNORECASE):
                canidates.append(impact['id'])

        return self.utils.resolve_lookup_candidates(canidates)

    def get_id_priority(self, query):
        result = self.priorities()
        canidates = list()
        for priority in result:
            if re.match(rf"(.+)?{query}(.+)?", priority['name'], re.IGNORECASE):
                canidates.append(priority['id'])

        return self.utils.resolve_lookup_candidates(canidates)

    def get_id_urgency(self, query):
        result = self.urgencies()
        canidates = list()
        for urgency in result:
            if re.match(rf"(.+)?{query}(.+)?", urgency['name'], re.IGNORECASE):
                canidates.append(urgency['id'])

        return self.utils.resolve_lookup_candidates(canidates)

    def get_id_entryType(self, query):
        result = self.entry_types()
        canidates = list()
        for entryType in result:
            if re.match(rf"(.+)?{query}(.+)?", entryType['name'], re.IGNORECASE):
                canidates.append(entryType['id'])

        return self.utils.resolve_lookup_candidates(canidates)

    def get_id_callType(self, query):
        result = self.call_types()
        canidates = list()
        for callType in result:
            if re.match(rf"(.+)?{query}(.+)?", callType['name'], re.IGNORECASE):
                canidates.append(callType['id'])

        return self.utils.resolve_lookup_candidates(canidates)

    def get_id_duration(self, query):
        result = self.durations()
        canidates = list()
        for callType in result:
            if re.match(rf"(.+)?{query}(.+)?", callType['name'], re.IGNORECASE):
                canidates.append(callType['id'])

        return self.utils.resolve_lookup_candidates(canidates)
    
    def create(self, caller, **kwargs):
        # Caller can be: email, uuid or unregisted user. We'll try it in that order.
        create_body = kwargs
        create_body['caller'] = caller     
        return self.utils.handle_topdesk_response(self.utils.post_to_topdesk("/tas/api/incidents/", self.utils.add_id_jsonbody(**create_body)))

    def update(self, incident, **kwargs):
        if self.utils.is_valid_uuid(incident):
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/incidents/id/{}".format(incident), self.utils.add_id_jsonbody(**kwargs)))
        else:            
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/incidents/number/{}".format(incident), self.utils.add_id_jsonbody(**kwargs)))

    def archive(self, incident, reason_id=None):
        if reason_id:
            param = {'id': reason_id}
        if self.utils.is_valid_uuid(incident):    
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/incidents/id/{}/archive".format(incident), param))
        else:
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/incidents/number/{}/archive".format(incident), param))

    def unarchive(self, incident):
        if self.utils.is_valid_uuid(incident):
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/incidents/id/{}/unarchive".format(incident), None))
        else:
            return self.utils.handle_topdesk_response(self.utils.put_to_topdesk("/tas/api/incidents/number/{}/unarchive".format(incident), None))

    def get_list(self, archived=None, page_size=100, query=None, **kwargs):
        return self.utils.handle_topdesk_response(self.utils.request_topdesk("/tas/api/incidents/", archived, page_size=page_size, query=query, extended_uri=kwargs))
