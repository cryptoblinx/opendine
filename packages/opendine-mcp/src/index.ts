#!/usr/bin/env node
import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";

// Base URL of the OpenDine API (no trailing slash) and an agent API key.
const OPENDINE_API_URL = (
  process.env.OPENDINE_API_URL || "http://localhost:8000"
).replace(/\/+$/, "");
const OPENDINE_API_KEY = process.env.OPENDINE_API_KEY || "";

const server = new Server(
  { name: "opendine-booking", version: "0.1.0" },
  { capabilities: { tools: {} } }
);

server.setRequestHandler(ListToolsRequestSchema, async () => ({
  tools: [
    {
      name: "get_restaurant_info",
      description:
        "Get information about an OpenDine restaurant including booking rules and whether agent bookings are accepted.",
      inputSchema: {
        type: "object",
        properties: {
          restaurant_slug: {
            type: "string",
            description: "The restaurant's unique slug identifier",
          },
        },
        required: ["restaurant_slug"],
      },
    },
    {
      name: "check_availability",
      description:
        "Check available time slots at an OpenDine restaurant for a given date and party size. Always call this before booking.",
      inputSchema: {
        type: "object",
        properties: {
          restaurant_slug: {
            type: "string",
            description: "The restaurant's unique slug identifier",
          },
          date: {
            type: "string",
            description: "Date in YYYY-MM-DD format",
          },
          party_size: {
            type: "number",
            description: "Number of guests (1–20)",
          },
        },
        required: ["restaurant_slug", "date", "party_size"],
      },
    },
    {
      name: "book_reservation",
      description:
        "Book a table at an OpenDine restaurant. Always confirm party size, date, time, and guest contact details before calling this.",
      inputSchema: {
        type: "object",
        properties: {
          restaurant_slug: {
            type: "string",
            description: "The restaurant's unique slug identifier",
          },
          date: { type: "string", description: "Date in YYYY-MM-DD format" },
          time: { type: "string", description: "Time in HH:MM format" },
          party_size: { type: "number", description: "Number of guests" },
          guest_name: { type: "string", description: "Full name of the guest" },
          guest_email: { type: "string", description: "Guest email address" },
          guest_phone: {
            type: "string",
            description: "Guest phone number (including country code)",
          },
          notes: {
            type: "string",
            description: "Optional special requests or notes",
          },
        },
        required: [
          "restaurant_slug",
          "date",
          "time",
          "party_size",
          "guest_name",
          "guest_email",
          "guest_phone",
        ],
      },
    },
    {
      name: "get_reservation",
      description: "Get details of an existing reservation by confirmation code.",
      inputSchema: {
        type: "object",
        properties: {
          confirmation_code: {
            type: "string",
            description: "Reservation confirmation code returned when booking",
          },
        },
        required: ["confirmation_code"],
      },
    },
    {
      name: "cancel_reservation",
      description: "Cancel an existing reservation by confirmation code.",
      inputSchema: {
        type: "object",
        properties: {
          confirmation_code: {
            type: "string",
            description: "Reservation confirmation code to cancel",
          },
        },
        required: ["confirmation_code"],
      },
    },
  ],
}));

async function apiFetch(
  path: string,
  options: RequestInit = {}
): Promise<unknown> {
  const url = `${OPENDINE_API_URL}${path}`;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...((options.headers as Record<string, string>) || {}),
  };
  if (OPENDINE_API_KEY) {
    headers["Authorization"] = `Bearer ${OPENDINE_API_KEY}`;
  }
  const response = await fetch(url, { ...options, headers });
  if (!response.ok) {
    const body = await response.text();
    throw new Error(`OpenDine API ${response.status}: ${body}`);
  }
  return response.json();
}

server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  try {
    switch (name) {
      case "get_restaurant_info": {
        const data = await apiFetch(
          `/api/v1/restaurants/${args!.restaurant_slug}`
        );
        return { content: [{ type: "text", text: JSON.stringify(data, null, 2) }] };
      }

      case "check_availability": {
        const params = new URLSearchParams({
          date: String(args!.date),
          party_size: String(args!.party_size),
        });
        const data = await apiFetch(
          `/api/v1/restaurants/${args!.restaurant_slug}/availability?${params}`
        );
        return { content: [{ type: "text", text: JSON.stringify(data, null, 2) }] };
      }

      case "book_reservation": {
        const data = await apiFetch(
          `/api/v1/restaurants/${args!.restaurant_slug}/reservations`,
          {
            method: "POST",
            body: JSON.stringify({
              date: args!.date,
              time: args!.time,
              party_size: args!.party_size,
              guest_name: args!.guest_name,
              guest_email: args!.guest_email,
              guest_phone: args!.guest_phone,
              notes: args!.notes,
            }),
          }
        );
        return { content: [{ type: "text", text: JSON.stringify(data, null, 2) }] };
      }

      case "get_reservation": {
        const data = await apiFetch(
          `/api/v1/reservations/${args!.confirmation_code}`
        );
        return { content: [{ type: "text", text: JSON.stringify(data, null, 2) }] };
      }

      case "cancel_reservation": {
        const data = await apiFetch(
          `/api/v1/reservations/${args!.confirmation_code}`,
          { method: "DELETE" }
        );
        return { content: [{ type: "text", text: JSON.stringify(data, null, 2) }] };
      }

      default:
        throw new Error(`Unknown tool: ${name}`);
    }
  } catch (error) {
    return {
      content: [
        {
          type: "text",
          text: `Error: ${error instanceof Error ? error.message : String(error)}`,
        },
      ],
      isError: true,
    };
  }
});

async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
}

main().catch(console.error);
