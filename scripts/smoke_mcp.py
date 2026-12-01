import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "backend.mcp_server"]
    )
    async with (
        stdio_client(params) as (stream_in, stream_out),
        ClientSession(stream_in, stream_out) as session,
    ):
        await session.initialize()
        tools = await session.list_tools()
        assert {tool.name for tool in tools.tools} == {
            "demo_sales",
            "demo_products",
            "demo_forecast",
            "demo_inventory",
        }
        result = await session.call_tool("demo_sales", {})
        assert not result.is_error
        output = result.structured_content or json.loads(result.content[0].text)
        assert output["observations"] == 2352
    print("MCP stdio handshake, tool listing, and demo sales passed.")


if __name__ == "__main__":
    asyncio.run(main())
