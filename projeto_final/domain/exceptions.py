class DomainError(Exception):
    """Base para erros previsíveis de domínio."""


class ValidationError(DomainError):
    """Violação de regra de negócio ou dado inválido."""


class PermissionDeniedError(DomainError):
    """Ação não permitida para o papel ou vínculo do usuário."""


class NotFoundError(DomainError):
    """Entidade solicitada não existe."""
