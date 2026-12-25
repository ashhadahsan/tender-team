"""The tender search as an MCP server, so Claude or another app can use it without the agents.

    claude mcp add tenders -- uv run --directory /path/to/tender-team python -m team.mcp_server
"""

from mcp.server import MCPServer

from team import ted

server = MCPServer("Tenders")


@server.tool()
async def search_tenders(words: str, country: str = "DEU", cpv: str = "", days_left: int = 14) -> list[ted.Hit]:
    """Search open public tenders in the EU. words: one or two words in the buyer's language, more words find less. country: three letters, for example DEU.
    cpv: the EU's product code, for example 72* for IT services. days_left: the least number of days until the deadline."""
    return await ted.search(words, country, cpv, days_left)


@server.tool()
async def read_tender(number: str) -> ted.Notice:
    """Read one tender by its number, for example 893285-2026: deadline, value, award points and all requirement texts."""
    return await ted.read(number)


if __name__ == "__main__":
    server.run()
