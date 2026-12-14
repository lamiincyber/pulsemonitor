"""OpenAPI documentation for error responses.

Every error leaves the API in the same envelope, ``{"error": {"code", "message", "details"}}``
(see ``core/errors.py``). Declaring it per route lets Swagger show which errors each endpoint
can return, with the real body shape.
"""

from typing import Any

from app.schemas.common import ErrorResponse

_DESCRIPTIONS = {
    401: "Não autenticado: token ausente, inválido, expirado ou revogado.",
    404: "Recurso não encontrado (ou pertence a outro usuário).",
    409: "Conflito com um recurso existente (ex.: nome ou e-mail já em uso).",
    422: "Dados inválidos.",
    429: "Limite de requisições atingido. Tente novamente em um minuto.",
}


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    return {
        code: {"model": ErrorResponse, "description": _DESCRIPTIONS[code]} for code in status_codes
    }
