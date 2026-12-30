from app.config import env


def normalize(text: str) -> str:
    return " ".join(text.split())[:800]


async def normalize_claim(note):
    if not env("CONTEXTFORGE_URL"):
        return normalize(note)
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    headers = {"Authorization": "Bearer " + env("CONTEXTFORGE_TOKEN", "")}
    async with streamablehttp_client(
        env("CONTEXTFORGE_URL"), headers=headers, timeout=10
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            matches = [
                t.name
                for t in tools
                if t.name.replace("-", "_").endswith("normalize_claim")
            ]
            if len(matches) != 1:
                raise PermissionError("Expected one normalization tool")
            result = await session.call_tool(matches[0], {"note": note})
            if result.isError or result.content[0].text != normalize(note):
                raise ValueError("Normalization mismatch")
            return result.content[0].text
