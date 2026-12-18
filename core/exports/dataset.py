# SPDX-License-Identifier: MIT
"""Modelo de dados tabulares usado por todos os exportadores."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Dataset:
    """Tabela pronta para exportação.

    columns: nomes na ordem exibida.
    rows: lista de listas (mesma ordem de columns; valores podem ser qualquer
    tipo serializável: str, int, float, None).
    kinds: tipo semântico por coluna ("text", "money", "int", "date") para os
    formatos humanos (Markdown/PDF) formatarem valores; formatos de máquina
    (CSV/JSON/ODS/XLSX) mantêm o valor original.
    """

    title: str
    columns: list[str]
    rows: list[list]
    kinds: dict[str, str] = field(default_factory=dict)
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        self.columns = [str(c) for c in self.columns]
        self.rows = [[("" if v is None else v) for v in row] for row in self.rows]
        width = len(self.columns)
        for i, row in enumerate(self.rows):
            if len(row) > width:
                raise ValueError(f"linha {i + 1} tem {len(row)} valores para {width} colunas")
            if len(row) < width:
                self.rows[i] = row + [""] * (width - len(row))

    def display(self, value, column: str):
        """Valor formatado para leitura humana (Markdown/PDF); célula vazia continua vazia."""
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return ""
        kind = self.kinds.get(column, "text")
        if kind == "money":
            from core.domain.money import format_brl

            return format_brl(int(value))
        if kind == "int":
            return str(int(value))
        return str(value)
