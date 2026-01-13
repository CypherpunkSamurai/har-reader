import json
import argparse
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from .parser import HarParser, HarFormatter


TOOL_DEFINITIONS = [
    Tool(
        name="list_requests",
        description="List all HTTP requests in a HAR file with their index, method, URL, and status. WebSocket requests are excluded.",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute path to the HAR file",
                }
            },
            "required": ["file_path"],
        },
    ),
    Tool(
        name="get_request",
        description="Get detailed request information for a specific entry, including headers, cookies, query parameters, and body.",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute path to the HAR file",
                },
                "index": {
                    "type": "integer",
                    "description": "Index of the request (0-based, from list_requests output)",
                },
            },
            "required": ["file_path", "index"],
        },
    ),
    Tool(
        name="get_response",
        description="Get detailed response information for a specific entry, including status, headers, cookies, and body content.",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute path to the HAR file",
                },
                "index": {
                    "type": "integer",
                    "description": "Index of the request (0-based, from list_requests output)",
                },
            },
            "required": ["file_path", "index"],
        },
    ),
    Tool(
        name="get_entry",
        description="Get both request and response details for a specific entry in one call.",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute path to the HAR file",
                },
                "index": {
                    "type": "integer",
                    "description": "Index of the request (0-based, from list_requests output)",
                },
            },
            "required": ["file_path", "index"],
        },
    ),
]


server = Server("har-reader")


def text_response(text: str) -> list[TextContent]:
    return [TextContent(type="text", text=text)]


def error_response(msg: str) -> list[TextContent]:
    return text_response(f"Error: {msg}")


@server.list_tools()
async def list_tools() -> list[Tool]:
    return TOOL_DEFINITIONS


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    try:
        if name not in ("list_requests", "get_request", "get_response", "get_entry"):
            return error_response(f"Unknown tool: {name}")

        file_path = arguments.get("file_path")
        if not file_path:
            return error_response("file_path is required")

        parser = HarParser(file_path)

        if name == "list_requests":
            requests = parser.list_requests()
            return text_response(HarFormatter.format_request_list(requests))

        index = arguments.get("index")
        if index is None:
            return error_response("index is required")

        if name == "get_request":
            req = parser.get_request(index)
            return text_response(HarFormatter.format_request_details(req))

        if name == "get_response":
            res = parser.get_response(index)
            return text_response(HarFormatter.format_response_details(res))

        if name == "get_entry":
            req = parser.get_request(index)
            res = parser.get_response(index)
            combined = (
                HarFormatter.format_request_details(req)
                + "\n\n"
                + HarFormatter.format_response_details(res)
            )
            return text_response(combined)

        return error_response(f"Unknown tool: {name}")

    except FileNotFoundError as e:
        return error_response(str(e))
    except IndexError as e:
        return error_response(str(e))
    except json.JSONDecodeError as e:
        return error_response(f"Invalid HAR file: {e}")
    except Exception as e:
        return error_response(f"{type(e).__name__}: {e}")


async def run_stdio():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream, write_stream, server.create_initialization_options()
        )


def main():
    arg_parser = argparse.ArgumentParser(description="HAR Reader MCP Server")
    arg_parser.add_argument("--stdio", action="store_true", help="Run in stdio mode")
    args = arg_parser.parse_args()

    if args.stdio:
        import asyncio

        asyncio.run(run_stdio())
    else:
        print("HAR Reader MCP Server")
        print("Usage: har-reader --stdio")
        print("\nThis is an MCP server for reading HAR files.")


if __name__ == "__main__":
    main()
