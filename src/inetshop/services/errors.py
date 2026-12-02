class DomainError(Exception):
    """Ожидаемая ошибка бизнес-правил приложения."""

class ValidationError(DomainError):
    pass

class NotFoundError(DomainError):
    pass

class PermissionDeniedError(DomainError):
    pass

class ConflictError(DomainError):
    pass
