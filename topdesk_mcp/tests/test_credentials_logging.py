import base64
import logging
from unittest.mock import Mock, patch
from topdesk_mcp._topdesk_sdk import connect

URL = "https://test.topdesk.net"
USERNAME = "test_user"
PASSWORD = "test_password"
CREDPAIR = base64.b64encode(f"{USERNAME}:{PASSWORD}".encode("utf-8")).decode("utf-8")

def assert_no_credentials(log_text):
    assert PASSWORD not in log_text
    assert CREDPAIR not in log_text

def test_connect_does_not_log_credentials(caplog):
    with caplog.at_level(logging.DEBUG):
        connect(URL, USERNAME, PASSWORD)

    # The debug log itself must still work, otherwise this test would prove nothing.
    assert "TOPdesk API connect object initialised." in caplog.text
    assert_no_credentials(caplog.text)

def test_request_does_not_log_credentials(caplog):
    response = Mock(status_code=200, text='{"number": "I-1"}', headers={"Content-Type": "application/json"})
    response.json.return_value = {"number": "I-1"}

    with caplog.at_level(logging.DEBUG), \
         patch("topdesk_mcp._utils.requests.get", return_value=response) as mock_get:
        result = connect(URL, USERNAME, PASSWORD).incident.get("I-1")

    # The credentials are sent to TOPdesk, but never written to the log.
    assert result == {"number": "I-1"}
    assert mock_get.call_args.kwargs["headers"]["Authorization"] == f"Basic {CREDPAIR}"
    assert_no_credentials(caplog.text)
