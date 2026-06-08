from transport_mcp.domain import RouteSummary
from transport_mcp.repositories.routes_repo import RoutesRepository


class RoutesService:
    def __init__(self, routes_repo: RoutesRepository) -> None:
        self._routes_repo = routes_repo

    async def list_all(self) -> list[RouteSummary]:
        return await self._routes_repo.list_active()
