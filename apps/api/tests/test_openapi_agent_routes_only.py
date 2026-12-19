"""The public API description lists only the AI-booking endpoints.

/.well-known/ai-plugin.json points AI agents to /openapi.json, so it stays
public. It used to list every route (admin, staff, webhooks);
now it describes only what an agent calls. The full description
is served only when DEBUG is on, like /docs.
"""

from urllib.parse import urlparse

AGENT_OPERATIONS = {
    "/api/v1/restaurants/{slug}": {"get"},
    "/api/v1/restaurants/{slug}/availability": {"get"},
    "/api/v1/restaurants/{slug}/reservations": {"post"},
    "/api/v1/reservations/{confirmation_code}": {"get", "delete"},
}


def _operations(description: dict) -> dict[str, set[str]]:
    return {path: set(item) for path, item in description["paths"].items()}


def test_public_description_lists_only_the_agent_endpoints(client):
    res = client.get("/openapi.json")
    assert res.status_code == 200
    assert _operations(res.json()) == AGENT_OPERATIONS


def test_the_plugin_manifest_points_at_that_description(client):
    manifest = client.get("/.well-known/ai-plugin.json").json()
    path = urlparse(manifest["api"]["url"]).path

    res = client.get(path)
    assert res.status_code == 200
    assert _operations(res.json()) == AGENT_OPERATIONS
