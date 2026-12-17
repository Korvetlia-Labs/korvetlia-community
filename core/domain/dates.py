# SPDX-License-Identifier: MIT
"""Validação de datas ISO (AAAA-MM-DD) usada pelos serviços e pela interface."""

from __future__ import annotations

import re
from datetime import date

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_date_opt(value, label: str = "data") -> str:
    """Valida uma data opcional: vazio continua vazio; senão exige AAAA-MM-DD válida."""
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    if not _DATE_RE.match(text):
        raise ValueError(f"{label} inválida (use AAAA-MM-DD): {value}")
    try:
        date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{label} inválida (use AAAA-MM-DD): {value}") from exc
    return text
