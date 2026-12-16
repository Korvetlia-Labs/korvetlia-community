# SPDX-License-Identifier: MIT
"""Internacionalização mínima viável: navegação e títulos principais por locale.

Estrutura preparada para pt-BR (padrão), en-US e es-419 (BCP 47). A interface
completa permanece majoritariamente em português; novas chaves entram aqui
com os três locales antes de serem usadas (teste de paridade em tests/).
"""

from __future__ import annotations

LOCALES = ("pt-BR", "en-US", "es-419")
DEFAULT_LOCALE = "pt-BR"

STRINGS: dict[str, dict[str, str]] = {
    "pt-BR": {
        "nav.dashboard": "Painel",
        "nav.crm": "CRM",
        "nav.products": "Produtos",
        "nav.sales": "Vendas",
        "nav.finance": "Financeiro",
        "nav.activities": "Atividades",
        "nav.contracts": "Contratos",
        "nav.projects": "Projetos",
        "nav.inventory": "Inventário",
        "nav.statement": "Extrato",
        "nav.calculators": "Calculadoras",
        "nav.templates": "Templates",
        "nav.kits": "Kits",
        "nav.settings": "Configurações",
        "app.tagline": "Offline-first · MIT",
        "settings.locale": "Idioma da navegação:",
    },
    "en-US": {
        "nav.dashboard": "Dashboard",
        "nav.crm": "CRM",
        "nav.products": "Products",
        "nav.sales": "Sales",
        "nav.finance": "Finance",
        "nav.activities": "Activities",
        "nav.contracts": "Contracts",
        "nav.projects": "Projects",
        "nav.inventory": "Inventory",
        "nav.statement": "Statement",
        "nav.calculators": "Calculators",
        "nav.templates": "Templates",
        "nav.kits": "Operational Kits",
        "nav.settings": "Settings",
        "app.tagline": "Offline-first · MIT",
        "settings.locale": "Navigation language:",
    },
    "es-419": {
        "nav.dashboard": "Panel",
        "nav.crm": "CRM",
        "nav.products": "Productos",
        "nav.sales": "Ventas",
        "nav.finance": "Finanzas",
        "nav.activities": "Actividades",
        "nav.contracts": "Contratos",
        "nav.projects": "Proyectos",
        "nav.inventory": "Inventario",
        "nav.statement": "Extracto",
        "nav.calculators": "Calculadoras",
        "nav.templates": "Plantillas",
        "nav.kits": "Kits operativos",
        "nav.settings": "Configuración",
        "app.tagline": "Offline-first · MIT",
        "settings.locale": "Idioma de navegación:",
    },
}


def normalize(locale: str | None) -> str:
    return locale if locale in LOCALES else DEFAULT_LOCALE


def t(key: str, locale: str | None = None) -> str:
    loc = normalize(locale)
    return STRINGS[loc].get(key) or STRINGS[DEFAULT_LOCALE].get(key) or key
