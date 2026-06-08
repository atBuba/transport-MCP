class TransportMcpError(Exception):
    """Base error for the transport MCP server."""


class RouteNotFoundError(TransportMcpError):
    pass


class ScheduleUnavailableError(TransportMcpError):
    pass


class DownloadError(TransportMcpError):
    pass


class ParseError(TransportMcpError):
    pass


class GeocodingError(TransportMcpError):
    pass


class OverpassError(TransportMcpError):
    pass
