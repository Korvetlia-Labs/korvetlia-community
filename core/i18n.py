# SPDX-License-Identifier: MIT
"""Textos de navegação em pt-BR (produto brasileiro, fase inicial exclusivamente pt-BR).

Outros idiomas somente serão adicionados se solicitados, discutidos e aprovados pela comunidade.
"""
from __future__ import annotations

LOCALES = ("pt-BR",)
DEFAULT_LOCALE = "pt-BR"

STRINGS: dict[str, dict[str, str]] = {
    "pt-BR": {
        "nav.dashboard": "Painel", "nav.crm": "CRM", "nav.products": "Produtos",
        "nav.sales": "Vendas", "nav.finance": "Financeiro", "nav.activities": "Atividades",
        "nav.contracts": "Contratos", "nav.projects": "Projetos", "nav.inventory": "Inventário",
        "nav.statement": "Extrato", "nav.calculators": "Calculadoras",
        "nav.templates": "Templates", "nav.kits": "Kits", "nav.settings": "Configurações",
        "nav.opportunities": "Oportunidades", "nav.purchases": "Compras", "nav.accounts": "Contas",
        "nav.export": "Exportar dados",
        "app.tagline": "Offline-first · MIT", "settings.locale": "Idioma:",
    },
}


def normalize(locale: str | None) -> str:
    return "pt-BR"


def t(key: str, locale: str | None = None) -> str:
    return STRINGS["pt-BR"].get(key) or key
