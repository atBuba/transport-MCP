from fastmcp import FastMCP

from transport_mcp.services.routes_service import RoutesService


def register(mcp: FastMCP, routes_service: RoutesService) -> None:
    @mcp.resource("transport://routes")
    async def list_routes() -> list[dict]:
        """List of all available transport routes."""
        routes = await routes_service.list_all()
        return [r.model_dump() for r in routes]
