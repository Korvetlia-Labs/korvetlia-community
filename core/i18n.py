# SPDX-License-Identifier: MIT
"""Textos de navegação em pt-BR (produto brasileiro, fase inicial exclusivamente pt-BR).

Outros idiomas somente serão adicionados se solicitados, discutidos e aprovados pela comunidade.
"""

from __future__ import annotations

LOCALES = ("pt-BR",)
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
        "nav.opportunities": "Oportunidades",
        "nav.purchases": "Compras",
        "nav.accounts": "Contas",
        "nav.export": "Exportar dados",
        "nav.reports": "Relatórios",
        "nav.documents": "Documentos",
        "nav.admin": "Administração",
        "nav.warehouses": "Depósitos",
        "nav.purchasing": "Compras avançadas",
        "nav.commercial": "Comercial",
        "nav.finance_adv": "Financeiro avançado",
        "app.tagline": "Offline-first · MIT",
        "settings.locale": "Idioma:",
    },
}


# Rótulos pt-BR para os códigos internos (enums do banco/API). A interface
# sempre exibe o rótulo; a entrada aceita tanto o rótulo quanto o código.
ENUM_LABELS: dict[str, dict[str, str]] = {
    "party_kind": {
        "customer": "Cliente",
        "supplier": "Fornecedor",
        "partner": "Parceiro",
        "lead": "Lead",
        "company": "Empresa",
        "person": "Pessoa",
    },
    "product_kind": {"product": "Produto", "service": "Serviço"},
    "sale_kind": {
        "sale": "Venda",
        "quote": "Orçamento",
        "order": "Pedido",
        "service_order": "Ordem de serviço",
    },
    "sale_status": {
        "draft": "Rascunho",
        "confirmed": "Confirmada",
        "paid": "Paga",
        "cancelled": "Cancelada",
    },
    "purchase_status": {
        "draft": "Rascunho",
        "confirmed": "Confirmada",
        "cancelled": "Cancelada",
    },
    "account_kind": {
        "bank": "Banco",
        "cash": "Caixa",
        "credit": "Cartão",
        "investment": "Investimento",
        "other": "Outro",
    },
    "movement_kind": {
        "receipt": "Recebimento",
        "payment": "Pagamento",
        "transfer_in": "Transferência recebida",
        "transfer_out": "Transferência enviada",
        "reversal_receipt": "Estorno de recebimento",
        "reversal_payment": "Estorno de pagamento",
        "opening": "Saldo inicial",
    },
    "finance_direction": {"receivable": "A receber", "payable": "A pagar"},
    "finance_status": {
        "pending": "Pendente",
        "partial": "Parcial",
        "paid": "Quitado",
        "cancelled": "Cancelado",
    },
    "opportunity_stage": {
        "qualification": "Qualificação",
        "proposal": "Proposta",
        "negotiation": "Negociação",
        "won": "Ganho",
        "lost": "Perdido",
    },
    "opportunity_status": {"open": "Em aberto", "won": "Ganha", "lost": "Perdida"},
    "activity_kind": {
        "call": "Ligação",
        "email": "E-mail",
        "meeting": "Reunião",
        "task": "Tarefa",
        "note": "Nota",
        "follow_up": "Follow-up",
    },
    "contract_status": {"active": "Ativo", "ended": "Encerrado", "cancelled": "Cancelado"},
    "project_status": {"active": "Ativo", "paused": "Pausado", "done": "Concluído", "cancelled": "Cancelado"},
    "theme": {"light": "Claro", "dark": "Escuro"},
    "import_entity": {
        "parties": "Clientes (parties)",
        "products": "Produtos (products)",
        "categories": "Categorias (categories)",
    },
    "task_priority": {"low": "Baixa", "medium": "Média", "high": "Alta", "urgent": "Urgente"},
    "unit_kind": {"unit": "Unidade", "department": "Departamento", "team": "Equipe", "division": "Divisão"},
    "document_entity": {
        "party": "Cliente/Fornecedor",
        "contract": "Contrato",
        "sale": "Venda",
        "purchase": "Compra",
        "project": "Projeto",
        "product": "Produto",
        "proposal": "Proposta",
        "other": "Outro",
    },
}


def enum_label(group: str, value: str) -> str:
    """Rótulo pt-BR de um código interno (ou o próprio valor se desconhecido)."""
    return ENUM_LABELS.get(group, {}).get(value, value)


def choices(group: str) -> list[str]:
    """Rótulos na ordem definida (para Spinners)."""
    return list(ENUM_LABELS.get(group, {}).values())


def normalize_choice(group: str, text, default: str = "") -> str:
    """Aceita rótulo pt-BR ou código interno e devolve o código interno."""
    raw = ("" if text is None else str(text)).strip()
    if not raw:
        return default
    labels = ENUM_LABELS.get(group, {})
    if raw in labels:
        return raw
    low = raw.casefold()
    for code, label in labels.items():
        if label.casefold() == low:
            return code
    return raw  # deixa o serviço validar/rejeitar com mensagem clara


def normalize(locale: str | None) -> str:
    return "pt-BR"


def t(key: str, locale: str | None = None) -> str:
    return STRINGS["pt-BR"].get(key) or key
