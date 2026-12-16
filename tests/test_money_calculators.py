# SPDX-License-Identifier: MIT
from decimal import Decimal

import pytest

from core.calculations import (
    apply_discount,
    break_even_units,
    compound_interest,
    financing_payment,
    gross_profit,
    margin_pct,
    markup_pct,
    net_profit,
    price_from_margin,
    price_from_markup,
    project_cashflow,
    simple_interest,
)
from core.domain.money import format_brl, parse_money_cents, split_installments


def test_margin_differs_from_markup():
    # preço 100, custo 60: margem 40% sobre preço; markup 66,6667% sobre custo
    assert margin_pct(100, 60) == Decimal("40.0000")
    assert markup_pct(100, 60) == Decimal("66.6667")


def test_price_from_margin_and_markup_are_inverse():
    assert price_from_margin(60, 40) == Decimal("100.00")
    assert price_from_markup(60, Decimal("66.6667")) == Decimal("100.00")


def test_price_from_margin_rejects_100pct():
    with pytest.raises(ValueError):
        price_from_margin(60, 100)


def test_discount_and_interest():
    assert apply_discount(200, 15) == Decimal("170.00")
    assert simple_interest(1000, 2, 12) == Decimal("240.00")
    assert compound_interest(1000, 2, 12) == Decimal("268.24")


def test_financing_zero_and_positive_rate():
    assert financing_payment(1200, 0, 12) == Decimal("100.00")
    pmt = financing_payment(12000, 2, 12)
    assert Decimal("1100") < pmt < Decimal("1150")


def test_break_even_requires_positive_contribution():
    assert break_even_units(5000, 100, 60) == Decimal("125.00")
    with pytest.raises(ValueError):
        break_even_units(5000, 50, 60)


def test_money_parsing_ptbr_and_formatting():
    assert parse_money_cents("1.234,56") == 123456
    assert parse_money_cents("0,99") == 99
    assert format_brl(123456) == "R$ 1.234,56"
    assert format_brl(-500) == "-R$ 5,00"


def test_split_installments_sums_exactly_in_cents():
    parts = split_installments(10000, 3)
    assert parts == [3334, 3333, 3333]
    assert sum(parts) == 10000
    assert sum(split_installments(1, 3)) == 1


def test_gross_net_profit_and_cashflow_projection():
    assert gross_profit(10000, 6000) == Decimal("4000.00")
    assert net_profit(10000, 6000, 1500, 300) == Decimal("2200.00")
    proj = project_cashflow(
        1000,
        [
            {"receitas": 500, "despesas": 200},
            {"receitas": 100, "despesas": 900},
        ],
    )
    assert proj == [Decimal("1300.00"), Decimal("500.00")]
