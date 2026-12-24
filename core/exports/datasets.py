# SPDX-License-Identifier: MIT
"""Conjuntos de dados exportáveis a partir dos serviços do aplicativo."""

from __future__ import annotations

from .dataset import Dataset


def _from_rows(title: str, rows, columns=None, kinds=None) -> Dataset:
    rows = [dict(r) for r in rows]
    if not rows:
        return Dataset(title, columns or [], [], kinds=kinds or {})
    columns = columns or [k for k in rows[0] if not k.startswith("_")]
    return Dataset(title, columns, [[r.get(c, "") for c in columns] for r in rows], kinds=kinds or {})


def parties(services) -> Dataset:
    return _from_rows("Clientes, fornecedores e contatos", services.crm.list_parties(include_archived=True))


def products(services) -> Dataset:
    return _from_rows(
        "Produtos e serviços",
        services.catalog.list_products(only_active=False),
        kinds={"price_cents": "money", "cost_cents": "money", "stock_milli": "int", "min_stock_milli": "int"},
    )


def financial_entries(services) -> Dataset:
    return _from_rows(
        "Contas a receber e a pagar",
        services.finance.list_entries(),
        kinds={"amount_cents": "money", "paid_cents": "money"},
    )


def sales(services) -> Dataset:
    return _from_rows("Vendas, orçamentos e ordens de serviço", services.sales.list_sales(), kinds={"total_cents": "money"})


def purchases(services) -> Dataset:
    return _from_rows("Compras", services.sales.list_purchases(), kinds={"total_cents": "money"})


def contracts(services) -> Dataset:
    return _from_rows("Contratos", services.contracts.list_contracts(), kinds={"amount_cents": "money"})


def projects(services) -> Dataset:
    return _from_rows("Projetos", services.projects.list_projects(), kinds={"budget_cents": "money"})


def activities(services) -> Dataset:
    return _from_rows("Atividades e follow-ups", services.crm.list_activities())


def opportunities(services) -> Dataset:
    return _from_rows("Oportunidades (pipeline)", services.crm.list_opportunities(), kinds={"value_cents": "money"})


def accounts(services) -> Dataset:
    rows = []
    for acc in services.finance.list_accounts():
        rows.append(
            {
                "name": acc["name"],
                "kind": acc["kind"],
                "opening_balance_cents": acc["opening_balance_cents"],
                "balance_cents": services.finance.account_balance(acc["id"]),
            }
        )
    return _from_rows(
        "Contas financeiras",
        rows,
        columns=["name", "kind", "opening_balance_cents", "balance_cents"],
        kinds={"opening_balance_cents": "money", "balance_cents": "money"},
    )


def cash_movements(services) -> Dataset:
    return _from_rows("Movimentos de caixa", services.finance.cash_movements(limit=10000), kinds={"amount_cents": "money"})


def user_templates(services) -> Dataset:
    return _from_rows(
        "Meus templates e kits",
        services.library.list_user_templates(),
        columns=["id", "name", "category", "source_kind", "source_id", "content", "updated_at"],
    )


def documents(services) -> Dataset:
    return _from_rows(
        "Documentos anexados (metadados)",
        services.documents.list_documents(),
        columns=["id", "entity_type", "entity_id", "title", "filename", "mime", "sha256", "size_bytes", "notes", "created_at"],
        kinds={"size_bytes": "int"},
    )


def stock_lots(services) -> Dataset:
    return _from_rows(
        "Lotes de estoque e validade",
        services.catalog.list_lots(),
        columns=["id", "product_id", "sku", "product_name", "lot_code", "expires_on", "location", "qty_milli", "created_at"],
        kinds={"qty_milli": "int"},
    )


def sales_goals(services) -> Dataset:
    return _from_rows(
        "Metas de vendas",
        services.sales.list_goals(),
        columns=["id", "period", "seller_party_id", "target_cents", "created_at", "updated_at"],
        kinds={"target_cents": "money"},
    )


def support_tickets(services) -> Dataset:
    return _from_rows(
        "Chamados de atendimento",
        services.support.list_tickets(),
        columns=[
            "number",
            "subject",
            "category",
            "priority",
            "status",
            "party_name",
            "assignee_username",
            "due_date",
            "resolved_at",
            "closed_at",
            "satisfaction",
            "created_at",
        ],
    )


def custom_fields(services) -> Dataset:
    return _from_rows(
        "Campos personalizados",
        services.custom_fields.list_definitions(include_inactive=True),
        columns=["id", "entity_type", "key", "name", "field_type", "required", "active", "position", "created_at"],
    )


def notifications(services) -> Dataset:
    return _from_rows(
        "Notificações locais",
        services.automation.list_notifications(limit=10000),
        columns=["title", "message", "kind", "entity_type", "entity_id", "read_at", "created_at"],
    )


def automation_runs(services) -> Dataset:
    return _from_rows(
        "Histórico de automações",
        services.automation.list_runs(limit=10000),
        columns=["rule_id", "status", "summary", "created_at"],
    )


def financial_budgets(services) -> Dataset:
    return _from_rows(
        "Orçamentos financeiros (gerencial)",
        services.finance.list_budgets(),
        columns=["period", "cost_center_name", "category_name", "amount_cents", "notes", "updated_at"],
        kinds={"amount_cents": "money"},
    )


BUILDERS = {
    "parties": parties,
    "products": products,
    "financial_entries": financial_entries,
    "sales": sales,
    "purchases": purchases,
    "contracts": contracts,
    "projects": projects,
    "activities": activities,
    "opportunities": opportunities,
    "accounts": accounts,
    "cash_movements": cash_movements,
    "user_templates": user_templates,
    "documents": documents,
    "stock_lots": stock_lots,
    "sales_goals": sales_goals,
    "support_tickets": support_tickets,
    "custom_fields": custom_fields,
    "notifications": notifications,
    "automation_runs": automation_runs,
    "financial_budgets": financial_budgets,
}

LABELS = {
    "parties": "Clientes e cadastros",
    "products": "Produtos e serviços",
    "financial_entries": "Contas a receber/pagar",
    "sales": "Vendas e orçamentos",
    "purchases": "Compras",
    "contracts": "Contratos",
    "projects": "Projetos",
    "activities": "Atividades",
    "opportunities": "Oportunidades",
    "accounts": "Contas financeiras",
    "cash_movements": "Movimentos de caixa",
    "user_templates": "Meus templates",
    "documents": "Documentos (metadados)",
    "stock_lots": "Lotes de estoque",
    "sales_goals": "Metas de vendas",
    "support_tickets": "Chamados de atendimento",
    "custom_fields": "Campos personalizados",
    "notifications": "Notificações locais",
    "automation_runs": "Histórico de automações",
    "financial_budgets": "Orçamentos financeiros",
}


def available_datasets() -> list[str]:
    return list(BUILDERS)


def build_dataset(name: str, services) -> Dataset:
    if name not in BUILDERS:
        raise ValueError(f"conjunto de dados desconhecido: {name} (use {'|'.join(BUILDERS)})")
    return BUILDERS[name](services)
