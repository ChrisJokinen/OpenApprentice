"""Typed errors exposed at the application boundary."""


class OpenApprenticeError(Exception):
    """Base class for expected, user-actionable application errors."""

    exit_code = 1


class InvalidInputError(OpenApprenticeError):
    """The command or supplied data is invalid."""

    exit_code = 2


class MissingConfigurationError(OpenApprenticeError):
    """The selected path is not an initialized environment."""

    exit_code = 3


class UnsupportedEnvironmentError(OpenApprenticeError):
    """The installed runtime or schema is unsupported."""

    exit_code = 4


class ExternalCommandError(OpenApprenticeError):
    """A requested external executable failed."""

    exit_code = 5


class UnsafePathError(InvalidInputError):
    """A path escapes its intended boundary or uses a disallowed symlink."""


class ConfigurationError(InvalidInputError):
    """A configuration document is invalid or incompatible."""


class AgentFrameworkError(OpenApprenticeError):
    """Base class for expected agent-framework failures."""


class AgentDefinitionError(AgentFrameworkError):
    """An agent definition or workflow is invalid."""

    exit_code = 2


class AgentNotFoundError(AgentFrameworkError):
    """An agent or workflow is not registered."""

    exit_code = 2


class ApprovalError(AgentFrameworkError):
    """An approval is invalid, expired, or unavailable."""

    exit_code = 2
