# SPDX-License-Identifier: MIT
"""Validação de datas ISO (AAAA-MM-DD) usada pelos serviços e pela interface."""

from __future__ import annotations

import re
from datetime import date

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_PERIOD_RE = re.compile(r"^\d{4}-\d{2}$")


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


def validate_period(value, label: str = "período") -> str:
    """Valida um período mensal no formato AAAA-MM."""
    text = str(value).strip() if value is not None else ""
    if not _PERIOD_RE.match(text):
        raise ValueError(f"{label} inválido (use AAAA-MM): {value}")
    month = int(text[5:7])
    if not 1 <= month <= 12:
        raise ValueError(f"{label} inválido (use AAAA-MM): {value}")
    return text
