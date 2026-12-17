# SPDX-License-Identifier: MIT
"""Dinheiro e quantidades.

Política: cálculos com ``Decimal`` (ROUND_HALF_UP); persistência em centavos
inteiros; quantidades em milésimos inteiros. Nunca float binário p/ dinheiro.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")

# "1.234" / "1.234.567" em pt-BR são milhares (sem vírgula decimal).
_THOUSANDS_ONLY = re.compile(r"^[1-9]\d{0,2}(\.\d{3})+$")


def _normalize_number(text: str) -> str:
    """Resolve separador decimal de forma previsível para o público pt-BR.

    - com vírgula: ponto é milhar e vírgula é decimal ("1.234,56" -> "1234.56");
    - sem vírgula e com grupos de 3 dígitos: ponto é milhar ("1.234" -> "1234");
    - caso contrário, ponto é decimal ("1234.56" continua "1234.56").
    """
    s = text.strip().replace(" ", "").replace("\u00a0", "")
    if "," in s:
        return s.replace(".", "").replace(",", ".")
    if _THOUSANDS_ONLY.match(s):
        return s.replace(".", "")
    return s


def to_decimal(value) -> Decimal:
    if isinstance(value, bool):
        return Decimal(int(value))
    if isinstance(value, Decimal):
        d = value
    elif isinstance(value, float):
        # str(float) evita artefatos binários na fronteira de entrada
        d = Decimal(str(value))
    else:
        try:
            d = Decimal(str(value).strip().replace(" ", ""))
        except (InvalidOperation, AttributeError) as exc:
            raise ValueError(f"valor numérico inválido: {value!r}") from exc
    if not d.is_finite():
        raise ValueError(f"valor numérico inválido (NaN/infinito): {value!r}")
    return d


def parse_decimal(text) -> Decimal:
    """Número decimal na convenção pt-BR (aceita '1.234,56', '0,5', '40%')."""
    if text is None or (isinstance(text, str) and not text.strip()):
        return Decimal("0")
    s = str(text).strip().replace("R$", "").replace("%", "").strip()
    try:
        return to_decimal(_normalize_number(s))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"número inválido: {text!r}") from exc


def parse_money_cents(text) -> int:
    """Aceita '1234.56', '1.234,56', '0,99', 1234 ou Decimal -> centavos."""
    if text is None or (isinstance(text, str) and not text.strip()):
        return 0
    if isinstance(text, int):
        return text * 100
    s = str(text).strip().replace("R$", "").strip()
    try:
        return int((to_decimal(_normalize_number(s)).quantize(CENT, rounding=ROUND_HALF_UP)) * 100)
    except (InvalidOperation, OverflowError) as exc:
        raise ValueError(f"valor monetário inválido: {text!r}") from exc


def format_brl(cents: int) -> str:
    v = (Decimal(int(cents)) / 100).quantize(CENT)
    sign = "-" if v < 0 else ""
    v = abs(v)
    int_part = int(v)
    grouped = f"{int_part:,}".replace(",", ".")
    return f"{sign}R$ {grouped},{int(v * 100) % 100:02d}"


def parse_qty_milli(text) -> int:
    if text is None or (isinstance(text, str) and not text.strip()):
        return 1000
    if isinstance(text, int):
        return text * 1000
    s = str(text).strip()
    try:
        return int((to_decimal(_normalize_number(s)) * 1000).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, OverflowError) as exc:
        raise ValueError(f"quantidade inválida: {text!r}") from exc


def format_qty(milli: int) -> str:
    v = Decimal(int(milli)) / 1000
    return format(v.normalize(), "f") if v == v.to_integral() else f"{v:.3f}".rstrip("0")


def split_installments(total_cents: int, n: int) -> list[int]:
    """Divide em centavos; o resto vai 1 centavo por parcela a partir da 1ª."""
    if n < 1:
        raise ValueError("número de parcelas deve ser >= 1")
    if total_cents < 0:
        raise ValueError("total não pode ser negativo")
    base, rem = divmod(total_cents, n)
    return [base + 1 if i < rem else base for i in range(n)]
