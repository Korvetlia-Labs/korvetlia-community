# SPDX-License-Identifier: MIT
"""Sanitização de saída para formatos interpretados por planilhas."""

from __future__ import annotations

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(value):
    """Neutraliza injeção de fórmula em CSV (OWASP: prefixar com \')."""
    if isinstance(value, str) and value[:1] in FORMULA_PREFIXES:
        return "'" + value
    return value
