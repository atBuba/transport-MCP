from abc import ABC, abstractmethod


class ScheduleParser(ABC):
    @abstractmethod
    async def parse(self, content: bytes, route_id: str) -> str:
        """Parse a downloaded source file into a markdown schedule document.

        The returned text should contain readable tables covering both
        directions and all day types of the route. Stops not present in the
        original document may be omitted — the markdown is consumed by an
        LLM client which handles natural-language follow-up.
        """
