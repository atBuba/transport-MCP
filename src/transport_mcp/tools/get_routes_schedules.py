from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from transport_mcp.domain import ScheduleDocument
from transport_mcp.exceptions import RouteNotFoundError, ScheduleUnavailableError
from transport_mcp.services.schedule_service import ScheduleService


def register(mcp: FastMCP, schedule_service: ScheduleService) -> None:
    @mcp.tool
    async def get_routes_schedules(route_id: str) -> ScheduleDocument:
        """Returns the full schedule for a route as a markdown document.

        The document contains tables for both directions and all day types
        (weekdays / saturday / sunday). Stops without explicit times in the
        carrier's source are omitted; the caller (an LLM) is expected to
        reason over the markdown directly when answering user questions.

        On cache miss the server downloads the source and asks the
        configured LLM to convert it; cached for 24h afterwards.
        """
        try:
            return await schedule_service.get_or_refresh(route_id)
        except (RouteNotFoundError, ScheduleUnavailableError) as exc:
            raise ToolError(str(exc)) from exc
