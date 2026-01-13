import json

import pytest

from har_reader.server import call_tool, text_response, error_response


SAMPLE_HAR = {
    "log": {
        "version": "1.2",
        "entries": [
            {
                "request": {
                    "method": "GET",
                    "url": "https://example.com/api/test",
                    "httpVersion": "HTTP/2.0",
                    "headers": [{"name": "Accept", "value": "*/*"}],
                    "cookies": [],
                    "queryString": [],
                },
                "response": {
                    "status": 200,
                    "statusText": "OK",
                    "httpVersion": "HTTP/2.0",
                    "headers": [],
                    "cookies": [],
                    "content": {"size": 13, "text": '{"status":"ok"}'},
                },
            },
        ],
    }
}


@pytest.fixture
def har_file(tmp_path):
    file_path = tmp_path / "test.har"
    file_path.write_text(json.dumps(SAMPLE_HAR))
    return str(file_path)


class TestServerHelpers:
    def test_text_response(self):
        result = text_response("hello")
        assert len(result) == 1
        assert result[0].type == "text"
        assert result[0].text == "hello"

    def test_error_response(self):
        result = error_response("something went wrong")
        assert "Error:" in result[0].text


class TestCallTool:
    @pytest.mark.asyncio
    async def test_list_requests(self, har_file):
        result = await call_tool("list_requests", {"file_path": har_file})
        assert len(result) == 1
        assert "Found 1 HTTP requests" in result[0].text
        assert "GET" in result[0].text
        assert "example.com" in result[0].text

    @pytest.mark.asyncio
    async def test_list_requests_missing_path(self):
        result = await call_tool("list_requests", {})
        assert "Error" in result[0].text
        assert "file_path" in result[0].text

    @pytest.mark.asyncio
    async def test_list_requests_file_not_found(self):
        result = await call_tool("list_requests", {"file_path": "/nonexistent.har"})
        assert "Error" in result[0].text

    @pytest.mark.asyncio
    async def test_get_request(self, har_file):
        result = await call_tool("get_request", {"file_path": har_file, "index": 0})
        text = result[0].text
        assert "REQUEST [0]" in text
        assert "Method: GET" in text
        assert "https://example.com/api/test" in text
        assert "HEADERS:" in text

    @pytest.mark.asyncio
    async def test_get_request_missing_index(self, har_file):
        result = await call_tool("get_request", {"file_path": har_file})
        assert "Error" in result[0].text
        assert "index" in result[0].text

    @pytest.mark.asyncio
    async def test_get_request_out_of_range(self, har_file):
        result = await call_tool("get_request", {"file_path": har_file, "index": 99})
        assert "Error" in result[0].text
        assert "out of range" in result[0].text

    @pytest.mark.asyncio
    async def test_get_response(self, har_file):
        result = await call_tool("get_response", {"file_path": har_file, "index": 0})
        text = result[0].text
        assert "RESPONSE [0]" in text
        assert "Status: 200 OK" in text
        assert "BODY" in text

    @pytest.mark.asyncio
    async def test_get_response_missing_index(self, har_file):
        result = await call_tool("get_response", {"file_path": har_file})
        assert "Error" in result[0].text

    @pytest.mark.asyncio
    async def test_get_entry(self, har_file):
        result = await call_tool("get_entry", {"file_path": har_file, "index": 0})
        text = result[0].text
        assert "REQUEST [0]" in text
        assert "RESPONSE [0]" in text

    @pytest.mark.asyncio
    async def test_unknown_tool(self, har_file):
        result = await call_tool("unknown_tool", {"file_path": har_file})
        assert "Error" in result[0].text
        assert "Unknown tool" in result[0].text

    @pytest.mark.asyncio
    async def test_invalid_json_har(self, tmp_path):
        bad_file = tmp_path / "bad.har"
        bad_file.write_text("not json")
        result = await call_tool("list_requests", {"file_path": str(bad_file)})
        assert "Error" in result[0].text
        assert "Invalid HAR" in result[0].text
