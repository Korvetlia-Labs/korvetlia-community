# SPDX-License-Identifier: MIT
"""Calculadoras profissionais — fórmulas centralizadas (app + planilha).

Todas retornam ``Decimal`` quantizado (ROUND_HALF_UP). Percentuais são
informados como unidade percentual: 30 significa 30%.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from core.domain.money import CENT, split_installments, to_decimal

__all__ = [
    "margin_pct",
    "markup_pct",
    "price_from_markup",
    "price_from_margin",
    "apply_discount",
    "apply_surcharge",
    "commission_amount",
    "simple_interest",
    "compound_interest",
    "financing_payment",
    "break_even_units",
    "gross_profit",
    "net_profit",
    "project_cashflow",
    "split_installments",
]

PCT = Decimal("0.0001")


def _q(v: Decimal, exp: Decimal = CENT) -> Decimal:
    try:
        return v.quantize(exp, rounding=ROUND_HALF_UP)
    except (InvalidOperation, OverflowError) as exc:
        raise ValueError("valor fora do limite representável") from exc


def margin_pct(price, cost) -> Decimal:
    """Margem sobre o preço de venda: (price-cost)/price*100."""
    p, c = to_decimal(price), to_decimal(cost)
    if p <= 0:
        raise ValueError("preço deve ser > 0 para margem")
    return _q((p - c) / p * 100, PCT)


def markup_pct(price, cost) -> Decimal:
    """Markup sobre o custo: (price-cost)/cost*100. Diferente da margem!"""
    p, c = to_decimal(price), to_decimal(cost)
    if c <= 0:
        raise ValueError("custo deve ser > 0 para markup")
    return _q((p - c) / c * 100, PCT)


def price_from_markup(cost, markup_pct_value) -> Decimal:
    c, m = to_decimal(cost), to_decimal(markup_pct_value)
    if c < 0:
        raise ValueError("custo não pode ser negativo")
    return _q(c * (1 + m / 100))


def price_from_margin(cost, margin_pct_value) -> Decimal:
    c, m = to_decimal(cost), to_decimal(margin_pct_value)
    if m >= 100:
        raise ValueError("margem deve ser < 100%")
    if c < 0:
        raise ValueError("custo não pode ser negativo")
    return _q(c / (1 - m / 100))


def apply_discount(value, discount_pct_value) -> Decimal:
    v, d = to_decimal(value), to_decimal(discount_pct_value)
    if not (0 <= d <= 100):
        raise ValueError("desconto deve estar entre 0 e 100%")
    return _q(v * (1 - d / 100))


def apply_surcharge(value, surcharge_pct_value) -> Decimal:
    v, s = to_decimal(value), to_decimal(surcharge_pct_value)
    if s < 0:
        raise ValueError("acréscimo não pode ser negativo")
    return _q(v * (1 + s / 100))


def commission_amount(base, rate_pct_value) -> Decimal:
    return _q(to_decimal(base) * to_decimal(rate_pct_value) / 100)


def simple_interest(principal, rate_per_period_pct, periods) -> Decimal:
    p, r, n = to_decimal(principal), to_decimal(rate_per_period_pct), int(periods)
    if n < 0 or p < 0:
        raise ValueError("principal/períodos inválidos")
    return _q(p * r / 100 * n)


def compound_interest(principal, rate_per_period_pct, periods) -> Decimal:
    p, r, n = to_decimal(principal), to_decimal(rate_per_period_pct), int(periods)
    if n < 0 or p < 0:
        raise ValueError("principal/períodos inválidos")
    return _q(p * ((1 + r / 100) ** n - 1))


def financing_payment(principal, rate_per_period_pct, periods) -> Decimal:
    """Parcela pela tabela Price: P*r/(1-(1+r)^-n). r=0 -> P/n."""
    p, r, n = to_decimal(principal), to_decimal(rate_per_period_pct) / 100, int(periods)
    if n < 1 or p < 0:
        raise ValueError("principal/períodos inválidos")
    if r < 0:
        raise ValueError("taxa de juros não pode ser negativa")
    if r == 0:
        return _q(p / n)
    try:
        factor = (1 + r) ** (-n)
    except (OverflowError, InvalidOperation) as exc:
        raise ValueError("parâmetros de financiamento fora do limite") from exc
    try:
        return _q(p * r / (1 - factor))
    except ZeroDivisionError as exc:
        raise ValueError("taxa de juros inválida") from exc


def break_even_units(fixed_costs, price, variable_unit_cost) -> Decimal:
    f, p, v = to_decimal(fixed_costs), to_decimal(price), to_decimal(variable_unit_cost)
    if f < 0:
        raise ValueError("custos fixos não podem ser negativos")
    if p < 0 or v < 0:
        raise ValueError("preço/custo variável não podem ser negativos")
    contrib = p - v
    if contrib <= 0:
        raise ValueError("margem de contribuição deve ser > 0 (preço > custo variável)")
    return _q(f / contrib, Decimal("0.01"))


def gross_profit(revenue, cogs) -> Decimal:
    return _q(to_decimal(revenue) - to_decimal(cogs))


def net_profit(revenue, cogs, operating_expenses, taxes=0) -> Decimal:
    return _q(to_decimal(revenue) - to_decimal(cogs) - to_decimal(operating_expenses) - to_decimal(taxes))


def project_cashflow(opening, periods) -> list[Decimal]:
    """periods: lista de dicts {receitas, despesas} (valores monetários).

    Retorna o saldo acumulado ao fim de cada período.
    """
    bal = to_decimal(opening)
    out = []
    for per in periods:
        bal += to_decimal(per.get("receitas", 0)) - to_decimal(per.get("despesas", 0))
        out.append(_q(bal))
    return out
