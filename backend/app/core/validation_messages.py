"""pt-BR messages for the most common Pydantic validation errors (shown in the UI)."""

from typing import Any

_TEMPLATES = {
    "missing": "Campo obrigatório.",
    "string_too_short": "Deve ter pelo menos {min_length} caractere(s).",
    "string_too_long": "Deve ter no máximo {max_length} caracteres.",
    "string_pattern_mismatch": "Formato inválido.",
    "greater_than_equal": "Deve ser maior ou igual a {ge}.",
    "less_than_equal": "Deve ser menor ou igual a {le}.",
    "int_parsing": "Informe um número inteiro.",
    "bool_parsing": "Informe verdadeiro ou falso.",
    "uuid_parsing": "Identificador inválido.",
    "enum": "Valor inválido. Opções: {expected}.",
    "literal_error": "Valor inválido. Opções: {expected}.",
    "value_error": "{error}",
    "json_invalid": "JSON inválido.",
    "extra_forbidden": "Campo não permitido.",
}


def translate(error: dict[str, Any]) -> str:
    location = error.get("loc") or ()
    if location and location[-1] == "email" and error.get("type") == "value_error":
        return "E-mail inválido."
    template = _TEMPLATES.get(error.get("type", ""))
    if template is None:
        return str(error.get("msg", "Valor inválido."))
    context = dict(error.get("ctx") or {})
    if "error" in context:
        context["error"] = str(context["error"])
    if error.get("type") == "value_error" and "error" not in context:
        return str(error.get("msg", "")).removeprefix("Value error, ")
    try:
        return template.format(**context)
    except (KeyError, IndexError):
        return str(error.get("msg", "Valor inválido."))
