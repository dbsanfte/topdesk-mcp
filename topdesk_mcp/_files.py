"""Passes files from TOPdesk on to the MCP client unchanged."""
import base64
import json
import os
import urllib.parse
from mcp import types

# Fixed list instead of the mimetypes module, which gives different answers per computer.
MIME_TYPES = {
    'pdf': 'application/pdf',
    'doc': 'application/msword',
    'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'xls': 'application/vnd.ms-excel',
    'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'ppt': 'application/vnd.ms-powerpoint',
    'pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    'odt': 'application/vnd.oasis.opendocument.text',
    'ods': 'application/vnd.oasis.opendocument.spreadsheet',
    'msg': 'application/vnd.ms-outlook',
    'eml': 'message/rfc822',
    'rtf': 'application/rtf',
    'zip': 'application/zip',
    'csv': 'text/csv',
    'txt': 'text/plain',
    'log': 'text/plain',
    'md': 'text/markdown',
    'htm': 'text/html',
    'html': 'text/html',
    'xml': 'application/xml',
    'json': 'application/json',
    'ics': 'text/calendar',
    'png': 'image/png',
    'jpg': 'image/jpeg',
    'jpeg': 'image/jpeg',
    'gif': 'image/gif',
    'webp': 'image/webp',
    'bmp': 'image/bmp',
    'tif': 'image/tiff',
    'tiff': 'image/tiff',
    'svg': 'image/svg+xml',
}
UNKNOWN_TYPE = 'application/octet-stream'

# Language models read only these image types. All other files are passed on as a resource.
IMAGE_TYPES = ('image/png', 'image/jpeg', 'image/gif', 'image/webp')


def type_from_name(filename):
    extension = os.path.splitext(filename or '')[1].lower().lstrip('.')
    return MIME_TYPES.get(extension, UNKNOWN_TYPE)


def type_from_content(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if data.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if data.startswith((b'GIF87a', b'GIF89a')):
        return 'image/gif'
    if data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        return 'image/webp'
    if data.startswith(b'%PDF-'):
        return 'application/pdf'
    return None


def to_mcp_content(filename, data, source):
    """Returns the file as MCP content: images as image, everything else as embedded resource."""
    mime_type = type_from_content(data) or type_from_name(filename)
    if mime_type in IMAGE_TYPES and not type_from_content(data):
        mime_type = UNKNOWN_TYPE  # named like an image, but it is none
    info = {'name': filename, 'type': mime_type, 'size': len(data), 'source': 'TOPdesk {}'.format(source)}
    encoded = base64.b64encode(data).decode('ascii')
    content = [types.TextContent(type='text', text=json.dumps(info, ensure_ascii=False))]
    if mime_type in IMAGE_TYPES:
        content.append(types.ImageContent.model_validate({'type': 'image', 'data': encoded, 'mimeType': mime_type}))
    else:
        uri = 'topdesk:///{}/{}'.format(urllib.parse.quote(source, safe=''), urllib.parse.quote(filename, safe=''))
        content.append(types.EmbeddedResource.model_validate(
            {'type': 'resource', 'resource': {'uri': uri, 'mimeType': mime_type, 'blob': encoded}}))
    return content


def list_or_download(utils, name, files, file_id, source):
    """
    Without file_id: a page that lists the files. With file_id: the file itself as MCP content.

    Args:
        name: Key for the list in the result, e.g. 'attachments'
        files: Dictionaries with 'id', 'name' and 'uri' (download path) plus any other details.
            Only files in this list can be downloaded.
    """
    if not file_id:
        return utils.build_page(name, [{key: value for key, value in file.items() if key != 'uri'} for file in files])
    file = next((file for file in files if file['id'] == file_id), None)
    if file is None:
        raise ValueError("There is no file with this id. Call the tool without an id to list all files.")
    response = utils.request_topdesk(file['uri'], accept='*/*')
    if response.status_code != 200:
        return utils.error_result(response)
    return to_mcp_content(file['name'], response.content, source)
