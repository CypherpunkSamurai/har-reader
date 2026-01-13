import json
from pathlib import Path

import pytest

from har_reader.parser import (
    HarParser,
    HarFormatter,
    RequestSummary,
    RequestDetails,
    ResponseDetails,
)


SAMPLE_HAR = {
    "log": {
        "version": "1.2",
        "entries": [
            {
                "request": {
                    "method": "GET",
                    "url": "https://example.com/api/users",
                    "httpVersion": "HTTP/2.0",
                    "headers": [
                        {"name": "Content-Type", "value": "application/json"},
                        {"name": "Authorization", "value": "Bearer token123"},
                    ],
                    "cookies": [
                        {"name": "session", "value": "abc123", "httpOnly": True}
                    ],
                    "queryString": [
                        {"name": "page", "value": "1"},
                        {"name": "limit", "value": "10"},
                    ],
                },
                "response": {
                    "status": 200,
                    "statusText": "OK",
                    "httpVersion": "HTTP/2.0",
                    "headers": [
                        {"name": "Content-Type", "value": "application/json"},
                    ],
                    "cookies": [],
                    "content": {
                        "size": 42,
                        "mimeType": "application/json",
                        "text": '{"users": [{"id": 1, "name": "John"}]}',
                    },
                },
            },
            {
                "request": {
                    "method": "POST",
                    "url": "https://example.com/api/users",
                    "httpVersion": "HTTP/2.0",
                    "headers": [
                        {"name": "Content-Type", "value": "application/json"},
                    ],
                    "cookies": [],
                    "queryString": [],
                    "postData": {
                        "mimeType": "application/json",
                        "text": '{"name": "Jane", "email": "jane@example.com"}',
                    },
                },
                "response": {
                    "status": 201,
                    "statusText": "Created",
                    "httpVersion": "HTTP/2.0",
                    "headers": [],
                    "cookies": [],
                    "content": {
                        "size": 25,
                        "mimeType": "application/json",
                        "text": '{"id": 2, "name": "Jane"}',
                    },
                },
            },
            {
                "_resourceType": "websocket",
                "request": {
                    "method": "GET",
                    "url": "wss://example.com/ws",
                    "httpVersion": "HTTP/1.1",
                    "headers": [],
                    "cookies": [],
                    "queryString": [],
                },
                "response": {
                    "status": 101,
                    "statusText": "Switching Protocols",
                    "httpVersion": "HTTP/1.1",
                    "headers": [],
                    "cookies": [],
                    "content": {},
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


@pytest.fixture
def parser(har_file):
    return HarParser(har_file)


class TestHarParser:
    def test_file_not_found(self):
        parser = HarParser("/nonexistent/file.har")
        with pytest.raises(FileNotFoundError):
            parser.list_requests()

    def test_list_requests_excludes_websockets(self, parser):
        requests = parser.list_requests()
        assert len(requests) == 2
        urls = [r.url for r in requests]
        assert "wss://example.com/ws" not in urls

    def test_list_requests_returns_correct_data(self, parser):
        requests = parser.list_requests()

        assert requests[0].index == 0
        assert requests[0].method == "GET"
        assert requests[0].url == "https://example.com/api/users"
        assert requests[0].status == 200
        assert requests[0].status_text == "OK"

        assert requests[1].index == 1
        assert requests[1].method == "POST"
        assert requests[1].status == 201

    def test_get_request_returns_details(self, parser):
        req = parser.get_request(0)

        assert isinstance(req, RequestDetails)
        assert req.index == 0
        assert req.method == "GET"
        assert req.url == "https://example.com/api/users"
        assert req.http_version == "HTTP/2.0"
        assert len(req.headers) == 2
        assert len(req.cookies) == 1
        assert len(req.query_string) == 2

    def test_get_request_with_post_data(self, parser):
        req = parser.get_request(1)

        assert req.method == "POST"
        assert req.post_data is not None
        assert "Jane" in req.post_data.get("text", "")

    def test_get_request_out_of_range(self, parser):
        with pytest.raises(IndexError):
            parser.get_request(99)

        with pytest.raises(IndexError):
            parser.get_request(-1)

    def test_get_response_returns_details(self, parser):
        res = parser.get_response(0)

        assert isinstance(res, ResponseDetails)
        assert res.index == 0
        assert res.status == 200
        assert res.status_text == "OK"
        assert res.http_version == "HTTP/2.0"
        assert len(res.headers) == 1
        assert "users" in res.content.get("text", "")

    def test_get_response_out_of_range(self, parser):
        with pytest.raises(IndexError):
            parser.get_response(99)

    def test_entry_count(self, parser):
        assert parser.entry_count() == 2

    def test_caching(self, parser):
        parser.list_requests()
        parser.list_requests()
        assert parser._data is not None
        assert parser._entries is not None


class TestHarFormatter:
    def test_format_headers_empty(self):
        result = HarFormatter.format_headers([])
        assert "(no headers)" in result

    def test_format_headers_with_data(self):
        headers = [
            {"name": "Content-Type", "value": "application/json"},
            {"name": "Authorization", "value": "Bearer xyz"},
        ]
        result = HarFormatter.format_headers(headers)
        assert "Content-Type: application/json" in result
        assert "Authorization: Bearer xyz" in result

    def test_format_cookies_empty(self):
        result = HarFormatter.format_cookies([])
        assert "(no cookies)" in result

    def test_format_cookies_with_flags(self):
        cookies = [
            {"name": "session", "value": "abc", "httpOnly": True, "secure": True},
            {"name": "pref", "value": "dark", "expires": "2025-01-01"},
        ]
        result = HarFormatter.format_cookies(cookies)
        assert "session: abc" in result
        assert "[httpOnly]" in result
        assert "[secure]" in result
        assert "expires: 2025-01-01" in result

    def test_format_body_no_body(self):
        result = HarFormatter.format_body(None)
        assert "(no body)" in result

    def test_format_body_empty(self):
        result = HarFormatter.format_body({"text": ""})
        assert "(empty body)" in result

    def test_format_body_binary(self):
        result = HarFormatter.format_body({"size": 1024, "encoding": "base64"})
        assert "binary data" in result
        assert "1024 bytes" in result
        assert "base64" in result

    def test_format_body_json_pretty_print(self):
        body = {"text": '{"key":"value"}', "mimeType": "application/json"}
        result = HarFormatter.format_body(body, "application/json")
        assert '"key": "value"' in result

    def test_format_body_truncation(self):
        long_text = "x" * 15000
        body = {"text": long_text}
        result = HarFormatter.format_body(body)
        assert "truncated" in result
        assert "15000 chars" in result

    def test_get_content_type(self):
        headers = [
            {"name": "Accept", "value": "*/*"},
            {"name": "content-type", "value": "text/html"},
        ]
        result = HarFormatter.get_content_type(headers)
        assert result == "text/html"

    def test_get_content_type_not_found(self):
        result = HarFormatter.get_content_type([])
        assert result == ""

    def test_format_request_list_empty(self):
        result = HarFormatter.format_request_list([])
        assert "No HTTP requests found" in result

    def test_format_request_list_with_data(self):
        requests = [
            RequestSummary(0, "GET", "https://example.com/api", 200, "OK"),
            RequestSummary(1, "POST", "https://example.com/data", 201, "Created"),
        ]
        result = HarFormatter.format_request_list(requests)
        assert "Found 2 HTTP requests" in result
        assert "[0] GET" in result
        assert "[1] POST" in result
        assert "Status: 200 OK" in result

    def test_format_request_list_truncates_long_urls(self):
        long_url = "https://example.com/" + "a" * 100
        requests = [RequestSummary(0, "GET", long_url, 200, "")]
        result = HarFormatter.format_request_list(requests)
        assert "..." in result

    def test_format_request_details(self):
        req = RequestDetails(
            index=0,
            method="GET",
            url="https://example.com/api",
            http_version="HTTP/2.0",
            headers=[{"name": "Accept", "value": "*/*"}],
            cookies=[],
            query_string=[{"name": "id", "value": "123"}],
            post_data=None,
        )
        result = HarFormatter.format_request_details(req)
        assert "REQUEST [0]" in result
        assert "Method: GET" in result
        assert "URL: https://example.com/api" in result
        assert "HEADERS:" in result
        assert "QUERY PARAMETERS:" in result
        assert "id: 123" in result

    def test_format_request_details_with_body(self):
        req = RequestDetails(
            index=0,
            method="POST",
            url="https://example.com/api",
            http_version="HTTP/2.0",
            headers=[],
            cookies=[],
            query_string=[],
            post_data={"mimeType": "application/json", "text": '{"key": "value"}'},
        )
        result = HarFormatter.format_request_details(req)
        assert "BODY" in result
        assert "application/json" in result

    def test_format_response_details(self):
        res = ResponseDetails(
            index=0,
            status=200,
            status_text="OK",
            http_version="HTTP/2.0",
            headers=[{"name": "Content-Type", "value": "text/plain"}],
            cookies=[],
            content={"size": 5, "text": "hello", "mimeType": "text/plain"},
        )
        result = HarFormatter.format_response_details(res)
        assert "RESPONSE [0]" in result
        assert "Status: 200 OK" in result
        assert "Size: 5 bytes" in result
        assert "hello" in result


class TestIntegrationWithRealHar:
    @pytest.fixture
    def real_har_path(self):
        path = Path(
            r"B:\Code\AI\opencode_plugins\opencode-antigravity-provider\antigravity_onboarding.har"
        )
        if not path.exists():
            pytest.skip("Real HAR file not available")
        return str(path)

    def test_parse_real_har(self, real_har_path):
        parser = HarParser(real_har_path)
        requests = parser.list_requests()
        assert len(requests) > 0

    def test_format_real_request(self, real_har_path):
        parser = HarParser(real_har_path)
        req = parser.get_request(0)
        formatted = HarFormatter.format_request_details(req)
        assert "REQUEST [0]" in formatted
        assert req.method in formatted

    def test_format_real_response(self, real_har_path):
        parser = HarParser(real_har_path)
        res = parser.get_response(0)
        formatted = HarFormatter.format_response_details(res)
        assert "RESPONSE [0]" in formatted
