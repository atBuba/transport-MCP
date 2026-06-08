from pydantic import BaseModel


class ScheduleDocument(BaseModel):
    """Markdown rendering of a route's full schedule.

    The markdown is produced by the LLM parser from the carrier's source
    document (DOCX / PDF / image). Tables inside cover both directions and
    all day types in a single document.
    """

    route_id: str
    content_md: str
    fetched_at: str
