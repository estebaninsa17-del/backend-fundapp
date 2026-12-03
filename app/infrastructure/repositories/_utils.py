from typing import Optional


def first_or_none(data: list[dict] | None) -> Optional[dict]:
    """Retorna el primer elemento de una lista de resultados o None."""
    return data[0] if data else None
