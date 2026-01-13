# har-reader

MCP server for reading and analyzing HAR (HTTP Archive) files.

## Usage

```bash
uvx --from git+https://github.com/CypherpunkSamurai/har-reader.git har-reader --stdio
```

## Tools

- `list_requests` - List all HTTP requests with index, method, URL, and status
- `get_request` - Get detailed request information (headers, cookies, body)
- `get_response` - Get detailed response information (headers, cookies, body)
- `get_entry` - Get both request and response in one call

## Configuration

Add this to your `mcp.json`:

```json
{
  "mcpServers": {
    "har-reader": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/CypherpunkSamurai/har-reader.git",
        "har-reader",
        "--stdio"
      ]
    }
  }
}
```
