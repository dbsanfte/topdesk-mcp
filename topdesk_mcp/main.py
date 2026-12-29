from fastmcp import FastMCP
from topdesk_mcp import _topdesk_sdk as topdesk_sdk
import asyncio
import os
import logging

# Set up logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    filename=os.getenv("LOG_FILE", None)
)

# Load config from environment variables
TOPDESK_URL = os.environ.get("TOPDESK_URL")
TOPDESK_USERNAME = os.environ.get("TOPDESK_USERNAME")
TOPDESK_PASSWORD = os.environ.get("TOPDESK_PASSWORD")

if not (TOPDESK_URL and TOPDESK_USERNAME and TOPDESK_PASSWORD):
    raise RuntimeError("Missing TOPdesk credentials. Set TOPDESK_URL, TOPDESK_USERNAME, and TOPDESK_PASSWORD as environment variables.")

# Initialise TOPdesk SDK
topdesk_client = topdesk_sdk.connect(TOPDESK_URL, TOPDESK_USERNAME, TOPDESK_PASSWORD)

# Initialise the MCP server
mcp = FastMCP("TOPdesk MCP Server")

###################
# HINTS
###################
@mcp.tool()
def topdesk_get_fiql_query_howto() -> str:
    """Get a hint on how to construct FIQL queries, with examples."""
    try:
        with open(os.path.join(os.path.dirname(__file__), "resources", "fiql_query_howto.md"), "r", encoding="utf-8") as file:
            return file.read()
    except Exception as e:
        return f"Error reading FIQL query guide: {str(e)}"

##################
# SCHEMAS
##################
@mcp.tool()
def topdesk_get_object_schemas() -> str:
    """Get the full object schemas for TOPdesk incidents and all their subfields."""
    try:
        with open(os.path.join(os.path.dirname(__file__), "resources", "object_schemas.yaml"), "r", encoding="utf-8") as file:
            return file.read()
    except Exception as e:
        return f"Error reading object schemas: {str(e)}"

#################
# INCIDENTS
#################
@mcp.tool()
def topdesk_get_incident(incident_id: str, concise: bool = True) -> dict:
    """Get a TOPdesk incident by UUID or by Incident Number (I-xxxxxx-xxx). Both formats are accepted.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident to retrieve.
        concise: Whether to return a concise version of the incident. Defaults to True.
    """
    if concise:
        return topdesk_client.incident.get_concise(incident=incident_id)
    else:
        return topdesk_client.incident.get(incident=incident_id)

@mcp.tool()
def topdesk_get_incidents_by_fiql_query(query: str, fields: str = "", page_size: int = 50, start: int = 0, sort: str = "") -> dict:
    """Get TOPdesk incidents by FIQL query, one page per call.

    Parameters:
        query: The FIQL query string to filter incidents.
        fields: Comma-separated incident fields to return, e.g. "number,briefDescription,request".
            Empty = compact default set. "all" = complete incident objects (large, use a small page_size).
        page_size: Incidents per call (1-500, default 50).
        start: Offset for paging. Use 'next_start' from the previous result.
        sort: Optional sort order, e.g. "callDate:desc" or "modificationDate:desc".

    Returns a dict with 'incidents', 'count', 'more_available' and 'next_start'.
    If more_available is true, call again with start=next_start or narrow the query.
    Use topdesk_get_incident for the full details of a single incident.
    """
    return topdesk_client.incident.get_page(query=query, fields=fields, page_size=page_size, start=start, sort=sort)

@mcp.tool()
def topdesk_get_incident_user_requests(incident_id: str) -> list:
    """Get all user requests on a TOPdesk incident.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident whose requests to retrieve.
    """
    return topdesk_client.incident.request.get_list(incident=incident_id)

@mcp.tool()
def topdesk_create_incident(caller_id: str, incident_fields: dict) -> dict:
    """Create a new TOPdesk incident.

    Parameters:
        caller_id: The ID of the caller creating the incident.
        incident_fields: A dictionary of fields for the new incident.
    """
    return topdesk_client.incident.create(caller=caller_id, **incident_fields)

@mcp.tool()
def topdesk_archive_incident(incident_id: str) -> dict:
    """Archive a TOPdesk incident.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident to archive.
    """
    return topdesk_client.incident.archive(incident=incident_id)

@mcp.tool()
def topdesk_unarchive_incident(incident_id: str) -> dict:
    """Unarchive a TOPdesk incident.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident to unarchive.
    """
    return topdesk_client.incident.unarchive(incident=incident_id)

@mcp.tool()
def topdesk_get_timespent_on_incident(incident_id: str) -> list:
    """Get all time spent entries for a TOPdesk incident.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident.
    """
    return topdesk_client.incident.timespent.get(incident=incident_id)

@mcp.tool()
def topdesk_register_timespent_on_incident(incident_id: str, time_spent: int) -> dict:
    """Register time spent on a TOPdesk incident.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident.
        time_spent: Time spent in minutes.
    """
    return topdesk_client.incident.timespent.register(incident=incident_id, timespent=time_spent)

@mcp.tool()
def topdesk_escalate_incident(incident_id: str, reason_id: str) -> dict:
    """Escalate a TOPdesk incident.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident to escalate.
        reason_id: The ID of the escalation reason.
    """
    return topdesk_client.incident.escalate(incident=incident_id, reason_id=reason_id)

@mcp.tool()
def topdesk_get_available_escalation_reasons() -> list:
    """Get all available escalation reasons for a TOPdesk incident.

    (No parameters)
    """
    return topdesk_client.incident.escalation_reasons()

@mcp.tool()
def topdesk_get_available_deescalation_reasons() -> list:
    """Get all available de-escalation reasons for a TOPdesk incident.

    (No parameters)
    """
    return topdesk_client.incident.deescalation_reasons()

@mcp.tool()
def topdesk_deescalate_incident(incident_id: str, reason_id: str) -> dict:
    """De-escalate a TOPdesk incident.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident to de-escalate.
        reason_id: The ID of the de-escalation reason.
    """
    return topdesk_client.incident.deescalate(incident=incident_id, reason_id=reason_id)

@mcp.tool()
def topdesk_get_progress_trail(incident_id: str, inlineimages: bool=True, force_images_as_data: bool=True) -> list:
    """Get the progress trail for a TOPdesk incident.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident.
        force_images_as_data: Whether to force images to be returned as base64 data. Defaults to True.
        inlineimages: Whether to include inline images in the progress trail. Defaults to True.
    """
    return topdesk_client.incident.get_progress_trail(
        incident=incident_id, 
        inlineimages=inlineimages,
        force_images_as_data=force_images_as_data
    )

# The tools that return files have no return annotation on purpose: with an output
# schema, FastMCP would send every file a second time as structured content.
@mcp.tool()
def topdesk_get_incident_attachments(incident_id: str, attachment_id: str = ""):
    """Get the original attachments of a TOPdesk incident (read-only).

    Without attachment_id: a dict with 'attachments' (id, name, type, size, ...) and 'count'.
    With attachment_id: exactly this file, unchanged. Images are returned as image content, all other files
    (PDF, Word, Excel, e-mail, ZIP, ...) as embedded resource.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident.
        attachment_id: id of one attachment from the list. Empty = list all attachments.

    If your client cannot open a file, use topdesk_get_incident_attachments_as_markdown.
    Images pasted into the texts of the incident are in topdesk_get_incident_images.
    """
    return topdesk_client.incident.attachments.get_files(incident=incident_id, attachment_id=attachment_id)

@mcp.tool()
def topdesk_get_incident_attachments_as_markdown(incident_id: str) -> list:
    """Get all attachments for a TOPdesk incident in Markdown format via pytesseract OCR.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident.
    """
    return topdesk_client.incident.attachments.download_attachments_as_markdown(incident=incident_id)

@mcp.tool()
def topdesk_get_complete_incident_overview(incident_id: str) -> dict:
    """Get a comprehensive overview of a TOPdesk incident including its details, progress trail, and attachments converted to Markdown.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident.
    """
    # Get incident details
    incident_details = topdesk_client.incident.get_concise(incident=incident_id)
    
    # Get progress trail
    progress_trail = topdesk_client.incident.get_progress_trail(
        incident=incident_id, 
        inlineimages=False,
        force_images_as_data=False
    )

    # Get attachments as markdown
    attachments = topdesk_client.incident.attachments.download_attachments_as_markdown(incident=incident_id)

    # Combine results into a comprehensive overview
    comprehensive_overview = {
        "incident": incident_details,
        "progress_trail": progress_trail,
        "attachments": attachments
    }
    
    return comprehensive_overview

@mcp.tool()
def topdesk_get_incident_images(incident_id: str, image_id: str = ""):
    """Get images that were pasted into the texts of a TOPdesk incident, e.g. screenshots (read-only).

    Without image_id: a dict with 'images' (id, type, size, ...) and 'count'. With image_id: the image itself.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident.
        image_id: id of one image from the list. Empty = list all images.

    Attached files are in topdesk_get_incident_attachments.
    """
    return topdesk_client.incident.get_images(incident=incident_id, image_id=image_id)

@mcp.tool()
def topdesk_get_incident_field_values(field: str, start: int = 0) -> dict:
    """List the values that can be selected in an incident field, with id and name (read-only).
    Useful to find the exact names for a FIQL query.

    Parameters:
        field: One of: categories, subcategories, statuses, call_types, entry_types, impacts, urgencies,
            priorities, durations, closure_codes, slas.
        start: Offset for paging. Use 'next_start' from the previous result.

    Returns a dict with 'values', 'count', 'more_available' and 'next_start'.
    """
    return topdesk_client.incident.get_field_values(field=field, start=start)

##################
# OPERATORS
##################
@mcp.tool()
def topdesk_get_operatorgroups_of_operator(operator_id: str) -> list:
    """Get a list of TOPdesk operator groups that an op is a member of, optionally by FIQL query or leave blank to return all groups.

    Parameters:
        operator_id: The ID of the TOPdesk operator whose groups to retrieve.
    """
    return topdesk_client.operator.get_operatorgroups(operator_id=operator_id)

@mcp.tool()
def topdesk_get_operator(operator_id: str) -> dict:
    """Get a TOPdesk operator by ID.

    Parameters:
        operator_id: The ID of the TOPdesk operator to retrieve.
    """
    return topdesk_client.operator.get(id=operator_id)

@mcp.tool()
def topdesk_get_operators_by_fiql_query(query: str) -> list:
    """Get TOPdesk operators by FIQL query.

    Parameters:
        query: The FIQL query string to filter operators.
    """
    return topdesk_client.operator.get_list(query=query)

@mcp.tool()
def topdesk_get_operatorgroups(query: str = "", fields: str = "", page_size: int = 100, start: int = 0) -> dict:
    """List or search TOPdesk operator groups (the teams that work on incidents), one page per call (read-only).

    Parameters:
        query: Optional FIQL query, e.g. "groupName=sw=IT". Archived groups are left out
            unless the query contains a condition on archived.
        fields: Comma-separated fields to return, e.g. "id,groupName,contact". Empty = id,groupName.
            "all" = every field (very long, use it with a query for one group).
        page_size: Groups per call (1-100, default 100).
        start: Offset for paging. Use 'next_start' from the previous result.

    Returns a dict with 'operatorgroups', 'count', 'more_available' and 'next_start'.
    """
    return topdesk_client.operatorgroup.get_page(query=query, fields=fields, page_size=page_size, start=start)

@mcp.tool()
def topdesk_get_operators_of_operatorgroup(operatorgroup_id: str, fields: str = "", start: int = 0) -> dict:
    """List the members of a TOPdesk operator group (read-only). Archived operators are left out.

    Parameters:
        operatorgroup_id: The UUID of the operator group, from topdesk_get_operatorgroups.
        fields: Comma-separated fields to return, e.g. "id,dynamicName,email,jobTitle". Empty = id,dynamicName. "all" = every field.
        start: Offset for paging. Use 'next_start' from the previous result.

    Returns a dict with 'operators', 'count', 'more_available' and 'next_start'.
    """
    return topdesk_client.operatorgroup.get_operators_page(operatorgroup_id=operatorgroup_id, fields=fields, start=start)

##################
# ACTIONS
##################
@mcp.tool()
def topdesk_add_action_to_incident(incident_id: str, text: str) -> dict:
    """Add an action (ie, reply/comment) to a TOPdesk incident. Only HTML formatting is supported.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident.
        text: The HTML-formatted content of the action to add.
    """
    return topdesk_client.incident.patch(incident=incident_id, action=text)

@mcp.tool()
def topdesk_get_incident_actions(incident_id: str) -> list:
    """Get all actions (ie, replies/comments) for a TOPdesk incident.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident.
    """
    return topdesk_client.incident.action.get_list(
        incident=incident_id
    )

@mcp.tool()
def topdesk_delete_incident_action(incident_id: str, action_id: str) -> dict:
    """Delete a specific action (ie, reply/comment) for a TOPdesk incident.

    Parameters:
        incident_id: The UUID or incident number of the TOPdesk incident.
        action_id: The ID of the action to delete.
    """
    return topdesk_client.incident.action.delete(incident=incident_id, actions_id=action_id)

################
# PERSONS
################
@mcp.tool()
def topdesk_get_person_by_query(query: str) -> list:
    """Get TOPdesk persons by FIQL query.

    Parameters:
        query: The FIQL query string to filter persons.
    """
    return topdesk_client.person.get_list(query=query)

@mcp.tool()
def topdesk_get_person(person_id: str) -> dict:
    """Get a TOPdesk person by ID.

    Parameters:
        person_id: The ID of the TOPdesk person to retrieve.
    """
    return topdesk_client.person.get(id=person_id)

@mcp.tool()
def topdesk_create_person(person: dict) -> dict:
    """Create a new TOPdesk person.

    Parameters:
        person: A dictionary of person fields to create.
    """
    return topdesk_client.person.create(**person)

@mcp.tool()
def topdesk_update_person(person_id: str, updated_fields: dict) -> dict:
    """Update an existing TOPdesk person.

    Parameters:
        person_id: The ID of the TOPdesk person to update.
        updated_fields: A dictionary of fields to update.
    """
    return topdesk_client.person.update(person=person_id, **updated_fields)

@mcp.tool()
def topdesk_archive_person(person_id: str, reason_id: str = None) -> dict:
    """Archive a TOPdesk person.

    Parameters:
        person_id: The ID of the TOPdesk person to archive.
        reason_id: Optional ID of the archive reason.
    """
    return topdesk_client.person.archive(person_id=person_id, reason_id=reason_id)

@mcp.tool()
def topdesk_unarchive_person(person_id: str) -> dict:
    """Unarchive a TOPdesk person.

    Parameters:
        person_id: The ID of the TOPdesk person to unarchive.
    """
    return topdesk_client.person.unarchive(person_id=person_id)

@mcp.tool()
def topdesk_get_persongroups(query: str = "", fields: str = "", page_size: int = 50, start: int = 0) -> dict:
    """List or search TOPdesk person groups (groups of callers), one page per call (read-only).

    Parameters:
        query: Optional FIQL query, e.g. "name=sw=IT". Archived groups are left out
            unless the query contains a condition on archived.
        fields: Comma-separated fields to return, e.g. "id,name". Empty = all fields.
        page_size: Groups per call (1-1000, default 50).
        start: Offset for paging. Use 'next_start' from the previous result.

    Returns a dict with 'persongroups', 'count', 'more_available' and 'next_start'.
    """
    return topdesk_client.persongroup.get_page(query=query, fields=fields, page_size=page_size, start=start)

@mcp.tool()
def topdesk_get_persons_of_persongroup(persongroup_id: str, fields: str = "", page_size: int = 50, start: int = 0) -> dict:
    """List the members of a TOPdesk person group, one page per call (read-only). Archived persons are left out.

    Parameters:
        persongroup_id: The UUID of the person group, from topdesk_get_persongroups.
        fields: Comma-separated fields to return, e.g. "id,dynamicName,email,jobTitle". Empty = id and names.
        page_size: Persons per call (1-5000, default 50).
        start: Offset for paging. Use 'next_start' from the previous result.

    Returns a dict with 'persons', 'count', 'more_available' and 'next_start'.
    """
    return topdesk_client.persongroup.get_persons(persongroup_id=persongroup_id, fields=fields, page_size=page_size, start=start)

@mcp.tool()
def topdesk_get_persongroups_of_person(person_id: str, fields: str = "", page_size: int = 50, start: int = 0) -> dict:
    """List the TOPdesk person groups that a person belongs to (read-only).

    Parameters:
        person_id: The UUID of the person.
        fields: Comma-separated fields to return, e.g. "id,name". Empty = all fields.
        page_size: Groups per call (1-5000, default 50).
        start: Offset for paging. Use 'next_start' from the previous result.

    Returns a dict with 'persongroups', 'count', 'more_available' and 'next_start'.
    """
    return topdesk_client.person.get_persongroups(person_id=person_id, fields=fields, page_size=page_size, start=start)

#########################
# BRANCHES AND LOCATIONS
#########################
@mcp.tool()
def topdesk_get_branches(branch_id: str = "", query: str = "", fields: str = "", start: int = 0) -> dict:
    """List or search TOPdesk branches (buildings and sites), or get one branch with all details (read-only).

    Parameters:
        branch_id: The UUID of one branch for all its details, such as the address. Empty = list branches.
        query: Optional FIQL query for the list, e.g. "name=sw=Main". Archived branches are left out
            unless the query contains a condition on archived.
        fields: Comma-separated fields for the list, e.g. "id,name,address". Empty = id and name.
        start: Offset for paging. Use 'next_start' from the previous result.

    The list is a dict with 'branches', 'count', 'more_available' and 'next_start'.
    """
    if branch_id:
        return topdesk_client.branch.get_details(branch_id=branch_id)
    return topdesk_client.branch.get_page(query=query, fields=fields, start=start)

@mcp.tool()
def topdesk_get_locations(location_id: str = "", query: str = "", fields: str = "", start: int = 0) -> dict:
    """List or search TOPdesk locations (rooms), or get one location with all details (read-only).

    Parameters:
        location_id: The UUID of one location for all its details. Empty = list locations.
        query: Optional FIQL query for the list, e.g. "branch.id==UUID" or "name=sw=A1". Archived locations
            are left out unless the query contains a condition on archived.
        fields: Comma-separated fields for the list, e.g. "id,name,capacity". Empty = id, name, roomNumber and branch.
        start: Offset for paging. Use 'next_start' from the previous result.

    The list is a dict with 'locations', 'count', 'more_available' and 'next_start'.
    """
    if location_id:
        return topdesk_client.location.get_details(location_id=location_id)
    return topdesk_client.location.get_page(query=query, fields=fields, start=start)

#####################
# KNOWLEDGE ITEMS
#####################
@mcp.tool()
def topdesk_search_knowledge_items(search_text: str = "", query: str = "", fields: str = "", page_size: int = 20, start: int = 0, language: str = "", include_archived: bool = False) -> dict:
    """Search TOPdesk knowledge items (read-only), one page per call.

    Parameters:
        search_text: Words that must all appear in title, description or keywords (case-insensitive).
            The first text search loads all knowledge items and takes a few seconds; results are cached for 5 minutes.
        query: Optional FIQL query on knowledge item fields, e.g. "news==true".
            Title, description and keywords cannot be used in FIQL; use search_text for them.
        fields: Comma-separated fields to return, e.g. "title,keywords". id and number are always returned
            and must not be listed. Empty = compact default set (title, description, status, modificationDate).
        page_size: Knowledge items per call (1-100, default 20).
        start: Offset for paging. Use 'next_start' from the previous result.
        language: Optional translation language, e.g. "de" or "en". Empty = default language.
        include_archived: Whether to include archived knowledge items. Defaults to False.

    Returns a dict with 'knowledge_items', 'count', 'more_available' and 'next_start'.
    Use topdesk_get_knowledge_item for the full content of a single knowledge item.
    """
    return topdesk_client.knowledge_item.get_page(
        search_text=search_text, query=query, fields=fields, page_size=page_size, start=start,
        language=language, archived=None if include_archived else False)

@mcp.tool()
def topdesk_get_knowledge_item(knowledge_item_id: str, language: str = "") -> dict:
    """Get a TOPdesk knowledge item including its content (read-only).

    Parameters:
        knowledge_item_id: The UUID or number of the knowledge item.
        language: Optional translation language, e.g. "de" or "en". Empty = default language.
    """
    return topdesk_client.knowledge_item.get(knowledge_item=knowledge_item_id, language=language)

@mcp.tool()
def topdesk_get_knowledge_item_attachments(knowledge_item_id: str, attachment_id: str = ""):
    """Get the original attachments and inline images of a TOPdesk knowledge item (read-only).

    Without attachment_id: a dict with 'files' (id, name, type, size, ...) and 'count'.
    With attachment_id: exactly this file, unchanged. Images are returned as image content,
    all other files as embedded resource.

    Parameters:
        knowledge_item_id: The UUID or number of the knowledge item.
        attachment_id: id of one file from the list. Empty = list all files.

    If your client cannot open a file, use topdesk_get_knowledge_item_attachment_as_markdown.
    """
    return topdesk_client.knowledge_item.get_files(knowledge_item=knowledge_item_id, attachment_id=attachment_id)

@mcp.tool()
def topdesk_get_knowledge_item_attachment_as_markdown(knowledge_item_id: str, attachment_id: str = "", start: int = 0) -> dict:
    """Get the text of the attachments of a TOPdesk knowledge item in Markdown format (read-only).

    Parameters:
        knowledge_item_id: The UUID or number of the knowledge item.
        attachment_id: id of one attachment. Empty = all attachments.
        start: Only together with attachment_id: character offset for reading on in a long text.
            Use 'next_start' from the previous result.

    Returns a dict with 'attachments' and 'count'.
    """
    return topdesk_client.knowledge_item.get_attachments_as_markdown(
        knowledge_item=knowledge_item_id, attachment_id=attachment_id, start=start)

@mcp.tool()
def topdesk_get_knowledge_folders(folder_id: str = "", query: str = "", page_size: int = 100, start: int = 0, language: str = "") -> dict:
    """List the folders of the TOPdesk knowledge base, or get one folder (read-only).

    Parameters:
        folder_id: The UUID or number of one folder. Empty = list folders.
        query: Optional FIQL query for the list, e.g. "parent.id==UUID" for subfolders. Archived folders
            are left out unless the query contains a condition on archived.
        page_size: Folders per call (1-1000, default 100).
        start: Offset for paging. Use 'next_start' from the previous result.
        language: Optional language of the texts, e.g. "de" or "en". Empty = default language.

    The list is a dict with 'folders', 'count', 'more_available' and 'next_start'.
    To list the knowledge items of a folder, use topdesk_search_knowledge_items with the query parent.id==UUID.
    """
    return topdesk_client.knowledge_item.get_folders(folder=folder_id, query=query, page_size=page_size, start=start, language=language)

def apply_enabled_tools():
    """Remove all tools that are not listed in ENABLED_TOOLS (comma-separated). Not set or empty = keep all tools."""
    enabled = {name.strip() for name in os.environ.get("ENABLED_TOOLS", "").split(",") if name.strip()}
    if not enabled:
        return

    if hasattr(mcp, "local_provider"):  # FastMCP 3
        available = {tool.name for tool in asyncio.run(mcp.list_tools())}
        remove_tool = mcp.local_provider.remove_tool
    else:  # FastMCP 2
        available = set(asyncio.run(mcp.get_tools()))
        remove_tool = mcp.remove_tool

    logger = logging.getLogger(__name__)
    for name in available - enabled:
        remove_tool(name)
    for name in sorted(enabled - available):
        logger.warning("ENABLED_TOOLS: unknown tool '%s' is ignored", name)
    active = sorted(available & enabled)
    logger.info("ENABLED_TOOLS: %d of %d tools active: %s", len(active), len(available), ", ".join(active) or "none")

def main():
    """Main function to run the MCP server."""
    transport = os.environ.get("TOPDESK_MCP_TRANSPORT", "stdio")
    host = os.environ.get("TOPDESK_MCP_HOST", "127.0.0.1")
    port = int(os.environ.get("TOPDESK_MCP_PORT", 3030))
    
    if transport not in ["stdio", "streamable-http", "sse"]:
        raise ValueError("Invalid transport type. Choose 'stdio', 'streamable-http', or 'sse'.")
    
    apply_enabled_tools()

    if transport == "stdio":
        mcp.run()    
    else:
        mcp.run(transport=transport, host=host, port=port)

if __name__ == "__main__":
    main()