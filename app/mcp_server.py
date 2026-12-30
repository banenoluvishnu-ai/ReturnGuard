from mcp.server.fastmcp import FastMCP

from app.tools.condition import normalize

server = FastMCP(
    "returns", host="0.0.0.0", port=8070, stateless_http=True, json_response=True
)


@server.tool()
def normalize_claim(note: str) -> str:
    """Normalize whitespace in an untrusted claim. No order access or financial actions."""
    return normalize(note)


if __name__ == "__main__":
    server.run(transport="streamable-http")
