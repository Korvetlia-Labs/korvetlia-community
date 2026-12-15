# SPDX-License-Identifier: MIT
"""Dinheiro e quantidades.

Política: cálculos com ``Decimal`` (ROUND_HALF_UP); persistência em centavos
inteiros; quantidades em milésimos inteiros. Nunca float binário p/ dinheiro.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")


def to_decimal(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, float):
        # str(float) evita artefatos binários na fronteira de entrada
        return Decimal(str(value))
    try:
        return Decimal(str(value).strip().replace(" ", ""))
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError(f"valor numérico inválido: {value!r}") from exc


def parse_money_cents(text) -> int:
    """Aceita '1234.56', '1.234,56', '0,99', 1234 ou Decimal -> centavos."""
    if text is None or (isinstance(text, str) and not text.strip()):
        return 0
    if isinstance(text, int):
        return text * 100
    s = str(text).strip().replace("R$", "").strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return int((to_decimal(s).quantize(CENT, rounding=ROUND_HALF_UP)) * 100)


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
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return int((to_decimal(s) * 1000).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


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
