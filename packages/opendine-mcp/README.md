# OpenDine MCP server

An [MCP](https://modelcontextprotocol.io) server that lets AI assistants look up restaurants, check availability and book tables through the OpenDine agent API (`/api/v1/...`).

## Tools

| Tool | What it does |
|---|---|
| `get_restaurant_info` | Restaurant details, booking rules, whether agent bookings are accepted |
| `check_availability` | Free time slots for a date and party size |
| `book_reservation` | Books a table and returns a confirmation code |
| `get_reservation` | Looks up a booking by confirmation code |
| `cancel_reservation` | Cancels a booking by confirmation code |

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `OPENDINE_API_URL` | `http://localhost:8000` | Base URL of your OpenDine API |
| `OPENDINE_API_KEY` | empty | Agent API key, needed to book, look up and cancel |

Reading restaurant info and availability works without a key. To create one, run this in `apps/api` (or inside the API container):

```bash
python bin/create_agent_key.py --label my-assistant
# optional: --restaurant-slug some-restaurant to limit the key to one restaurant
```

The key is printed once; only its hash is stored.

## Build and run

```bash
pnpm --filter @opendine/mcp-server build
OPENDINE_API_URL=http://localhost:8000 OPENDINE_API_KEY=<your key> node packages/opendine-mcp/dist/index.js
```

## Use with an MCP client

Example client config (Claude Desktop and similar):

```json
{
  "mcpServers": {
    "opendine": {
      "command": "node",
      "args": ["/path/to/opendine/packages/opendine-mcp/dist/index.js"],
      "env": {
        "OPENDINE_API_URL": "http://localhost:8000",
        "OPENDINE_API_KEY": "<your key>"
      }
    }
  }
}
```
