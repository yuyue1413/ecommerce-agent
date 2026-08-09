class AgentError(Exception):
    """Base class for controlled agent errors."""


class ToolValidationError(AgentError):
    """Raised when tool input does not match the tool schema."""


class ToolExecutionError(AgentError):
    """Raised when a registered tool fails during execution."""


class GuardBlockedError(AgentError):
    """Raised when a graph guard blocks an unsafe or unauthorized action."""


class GraphExecutionError(AgentError):
    """Raised when the graph runner cannot complete a turn."""
