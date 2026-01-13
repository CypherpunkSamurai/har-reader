import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class RequestSummary:
    index: int
    method: str
    url: str
    status: int | str
    status_text: str


@dataclass
class RequestDetails:
    index: int
    method: str
    url: str
    http_version: str
    headers: list[dict]
    cookies: list[dict]
    query_string: list[dict]
    post_data: dict | None


@dataclass
class ResponseDetails:
    index: int
    status: int | str
    status_text: str
    http_version: str
    headers: list[dict]
    cookies: list[dict]
    content: dict


class HarParser:
    def __init__(self, file_path: str):
        self.file_path = file_path
        self._data: dict | None = None
        self._entries: list[dict] | None = None

    def _load(self) -> dict:
        if self._data is not None:
            return self._data
        path = Path(self.file_path)
        if not path.exists():
            raise FileNotFoundError(f"HAR file not found: {self.file_path}")
        with open(path, "r", encoding="utf-8") as f:
            data: dict = json.load(f)
        self._data = data
        return data

    def _get_entries(self) -> list[dict]:
        if self._entries is None:
            data = self._load()
            entries = data.get("log", {}).get("entries", [])
            self._entries = [e for e in entries if not self._is_websocket(e)]
        return self._entries

    def _is_websocket(self, entry: dict) -> bool:
        if entry.get("_resourceType") == "websocket":
            return True
        url = entry.get("request", {}).get("url", "")
        return url.startswith("wss://") or url.startswith("ws://")

    def list_requests(self) -> list[RequestSummary]:
        results = []
        for i, entry in enumerate(self._get_entries()):
            req = entry.get("request", {})
            res = entry.get("response", {})
            results.append(
                RequestSummary(
                    index=i,
                    method=req.get("method", "?"),
                    url=req.get("url", "?"),
                    status=res.get("status", "?"),
                    status_text=res.get("statusText", ""),
                )
            )
        return results

    def get_request(self, index: int) -> RequestDetails:
        entries = self._get_entries()
        if index < 0 or index >= len(entries):
            raise IndexError(f"index {index} out of range (0-{len(entries) - 1})")

        req = entries[index].get("request", {})
        return RequestDetails(
            index=index,
            method=req.get("method", "?"),
            url=req.get("url", "?"),
            http_version=req.get("httpVersion", "?"),
            headers=req.get("headers", []),
            cookies=req.get("cookies", []),
            query_string=req.get("queryString", []),
            post_data=req.get("postData"),
        )

    def get_response(self, index: int) -> ResponseDetails:
        entries = self._get_entries()
        if index < 0 or index >= len(entries):
            raise IndexError(f"index {index} out of range (0-{len(entries) - 1})")

        res = entries[index].get("response", {})
        return ResponseDetails(
            index=index,
            status=res.get("status", "?"),
            status_text=res.get("statusText", ""),
            http_version=res.get("httpVersion", "?"),
            headers=res.get("headers", []),
            cookies=res.get("cookies", []),
            content=res.get("content", {}),
        )

    def entry_count(self) -> int:
        return len(self._get_entries())


class HarFormatter:
    MAX_BODY_LENGTH = 10000

    @staticmethod
    def format_headers(headers: list[dict]) -> str:
        if not headers:
            return "  (no headers)"
        return "\n".join(
            f"  {h.get('name', '')}: {h.get('value', '')}" for h in headers
        )

    @staticmethod
    def format_cookies(cookies: list[dict]) -> str:
        if not cookies:
            return "  (no cookies)"
        lines = []
        for c in cookies:
            line = f"  {c.get('name', '')}: {c.get('value', '')}"
            if c.get("expires"):
                line += f" (expires: {c['expires']})"
            if c.get("httpOnly"):
                line += " [httpOnly]"
            if c.get("secure"):
                line += " [secure]"
            lines.append(line)
        return "\n".join(lines)

    @staticmethod
    def get_content_type(headers: list[dict]) -> str:
        for h in headers:
            if h.get("name", "").lower() == "content-type":
                return h.get("value", "")
        return ""

    @classmethod
    def format_body(cls, body: dict | None, content_type: str = "") -> str:
        if not body:
            return "(no body)"

        text = body.get("text", "")
        if not text:
            size = body.get("size", 0)
            if size > 0:
                encoding = body.get("encoding", "")
                if encoding == "base64":
                    return f"(binary data, {size} bytes, base64 encoded)"
                return f"(binary data, {size} bytes)"
            return "(empty body)"

        if "json" in content_type.lower():
            try:
                parsed = json.loads(text)
                return json.dumps(parsed, indent=2)
            except json.JSONDecodeError:
                pass

        if len(text) > cls.MAX_BODY_LENGTH:
            return (
                text[: cls.MAX_BODY_LENGTH]
                + f"\n... (truncated, total {len(text)} chars)"
            )

        return text

    @classmethod
    def format_request_list(cls, requests: list[RequestSummary]) -> str:
        if not requests:
            return "No HTTP requests found in HAR file."

        lines = [f"Found {len(requests)} HTTP requests:\n"]
        for r in requests:
            display_url = r.url if len(r.url) <= 100 else r.url[:97] + "..."
            lines.append(f"[{r.index}] {r.method} {display_url}")
            lines.append(f"    Status: {r.status} {r.status_text}")
        return "\n".join(lines)

    @classmethod
    def format_request_details(cls, req: RequestDetails) -> str:
        content_type = cls.get_content_type(req.headers)

        lines = [
            f"REQUEST [{req.index}]",
            "=" * 60,
            f"Method: {req.method}",
            f"URL: {req.url}",
            f"HTTP Version: {req.http_version}",
            "",
            "HEADERS:",
            cls.format_headers(req.headers),
            "",
            "COOKIES:",
            cls.format_cookies(req.cookies),
        ]

        if req.query_string:
            lines.extend(["", "QUERY PARAMETERS:"])
            for q in req.query_string:
                lines.append(f"  {q.get('name', '')}: {q.get('value', '')}")

        if req.post_data:
            mime = req.post_data.get("mimeType", content_type)
            lines.extend(
                [
                    "",
                    f"BODY (Content-Type: {mime}):",
                    cls.format_body(req.post_data, mime),
                ]
            )

        return "\n".join(lines)

    @classmethod
    def format_response_details(cls, res: ResponseDetails) -> str:
        content_type = cls.get_content_type(res.headers)
        mime = res.content.get("mimeType", content_type)
        size = res.content.get("size", 0)

        lines = [
            f"RESPONSE [{res.index}]",
            "=" * 60,
            f"Status: {res.status} {res.status_text}",
            f"HTTP Version: {res.http_version}",
            "",
            "HEADERS:",
            cls.format_headers(res.headers),
            "",
            "COOKIES:",
            cls.format_cookies(res.cookies),
            "",
            f"BODY (Content-Type: {mime}, Size: {size} bytes):",
            cls.format_body(res.content, mime),
        ]

        return "\n".join(lines)
