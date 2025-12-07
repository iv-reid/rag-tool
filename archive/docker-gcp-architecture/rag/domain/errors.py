"""Domain errors - Business exceptions with no external dependencies."""


class DomainError(Exception):
    """Base domain error."""

    pass


class ValidationError(DomainError):
    """Validation failed."""

    pass


class ResourceNotFoundError(DomainError):
    """Requested resource not found."""

    pass


class RetrievalError(DomainError):
    """Failed to retrieve documents."""

    pass


class GenerationError(DomainError):
    """Failed to generate response."""

    pass


class RateLimitError(DomainError):
    """Rate limit exceeded."""

    pass
