# SPDX-License-Identifier: MIT
"""Correções de qualidade da v0.6.0: casos de borda da exportação universal."""

from __future__ import annotations

import pytest

from core.exports import Dataset, export_dataset


def test_display_handles_empty_money_and_int():
    ds = Dataset("X", ["Valor", "Qtd"], [["", ""]], kinds={"Valor": "money", "Qtd": "int"})
    assert ds.display("", "Valor") == ""
    assert ds.display("", "Qtd") == ""
    assert ds.display(1234, "Valor") == "R$ 12,34"
    assert ds.display(3000, "Qtd") == "3000"


@pytest.mark.parametrize("fmt", ["md", "pdf"])
def test_human_formats_with_empty_money_cell(tmp_path, fmt):
    ds = Dataset("Com vazio", ["Nome", "Valor (R$)"], [["A", ""], ["B", 500]], kinds={"Valor (R$)": "money"})
    path = export_dataset(ds, tmp_path, fmt)[fmt]
    assert path.exists() and path.stat().st_size > 0
