# SPDX-License-Identifier: MIT
"""API REST local (opcional), vinculada por padrão apenas a 127.0.0.1.

Executar:  uvicorn api.app:app --host 127.0.0.1 --port 8765
Documentação interativa: OpenAPI gerada pelo FastAPI em /docs.
O aplicativo desktop NÃO depende desta API. Sem autenticação remota,
sem telemetria e sem coleta de credenciais de terceiros.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hmac
import os
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from core.calculations import (
    apply_discount,
    apply_surcharge,
    break_even_units,
    commission_amount,
    compound_interest,
    financing_payment,
    margin_pct,
    markup_pct,
    simple_interest,
)
from core.repositories.database import Database
from core.services import (
    CatalogService,
    ContractService,
    CrmService,
    DashboardService,
    DocumentService,
    FinanceService,
    LibraryService,
    ProjectService,
    SalesService,
)


class PartyIn(BaseModel):
    name: str
    kind: str = "customer"
    document: str = ""
    email: str = ""


class EntryIn(BaseModel):
    direction: str
    amount_cents: int
    description: str = ""
    due_date: str = ""
    competence_date: str = ""
    party_id: str | None = None


class CalcIn(BaseModel):
    kind: str
    a: float
    b: float = 0
    c: float = 0


class ActivityIn(BaseModel):
    title: str
    party_id: str | None = None
    kind: str = "note"
    description: str = ""
    due_date: str = ""


class ContractIn(BaseModel):
    title: str
    party_id: str | None = None
    amount_cents: int = 0
    start_date: str = ""
    end_date: str = ""


class RecurringIn(BaseModel):
    direction: str
    amount_cents: int
    n: int
    first_due_date: str
    interval_months: int = 1
    description: str = ""


class ProjectIn(BaseModel):
    name: str
    party_id: str | None = None
    budget_cents: int = 0
    start_date: str = ""
    end_date: str = ""
    description: str = ""


class ProjectTaskIn(BaseModel):
    title: str
    due_date: str = ""
    assignee: str = ""
    priority: str = "medium"
    parent_task_id: str | None = None
    notes: str = ""


class ProjectTaskUpdateIn(BaseModel):
    title: str | None = None
    due_date: str | None = None
    assignee: str | None = None
    priority: str | None = None
    notes: str | None = None


class TaskDoneIn(BaseModel):
    done: bool = True


class SaleItemIn(BaseModel):
    product_id: str | None = None
    description: str = ""
    qty_milli: int = 1000
    unit_price_cents: int | None = None
    discount_cents: int = 0


class SaleIn(BaseModel):
    kind: str = "sale"
    party_id: str | None = None
    items: list[SaleItemIn]
    discount_cents: int = 0
    competence_date: str = ""
    notes: str = ""
    seller_party_id: str | None = None
    commission_pct_x100: int = 0


class PurchaseItemIn(BaseModel):
    product_id: str | None = None
    description: str = ""
    qty_milli: int = 1000
    unit_cost_cents: int = 0


class PurchaseIn(BaseModel):
    supplier_party_id: str | None = None
    items: list[PurchaseItemIn]
    discount_cents: int = 0
    competence_date: str = ""
    notes: str = ""


class ConfirmIn(BaseModel):
    due_date: str = ""
    account_id: str | None = None


class ConvertIn(BaseModel):
    target_kind: str


class OpportunityIn(BaseModel):
    title: str
    party_id: str | None = None
    value_cents: int = 0
    stage: str = "qualification"
    probability: int = 0
    expected_close_date: str = ""
    source: str = ""
    notes: str = ""


class MoveIn(BaseModel):
    stage: str


class LotIn(BaseModel):
    product_id: str
    lot_code: str = ""
    qty_milli: int
    expires_on: str = ""
    location: str = ""
    unit_cost_cents: int = 0


class ConsumeLotIn(BaseModel):
    qty_milli: int
    notes: str = ""


class DocumentIn(BaseModel):
    entity_type: str = "other"
    entity_id: str = ""
    title: str
    filename: str
    content_base64: str
    mime: str = ""
    notes: str = ""


class GoalIn(BaseModel):
    period: str
    target_cents: int
    seller_party_id: str = ""


class ClosingIn(BaseModel):
    period: str
    notes: str = ""


class ReopenIn(BaseModel):
    reason: str = ""


class InventoryIn(BaseModel):
    counts_milli: dict[str, int]
    reason: str = "Inventário via API"


class LateChargesIn(BaseModel):
    today: str
    monthly_rate_pct: float = 0
    fine_pct: float = 0


def create_app(db_path: str | None = None) -> FastAPI:
    from core.paths import default_db_path

    path = db_path or str(default_db_path())
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = Database(path)
    finance = FinanceService(db)
    catalog = CatalogService(db)
    services: dict[str, Any] = {
        "crm": CrmService(db),
        "catalog": catalog,
        "finance": finance,
        "sales": SalesService(db, catalog, finance=finance),
        "dashboard": DashboardService(db, finance),
        "library": LibraryService(db),
        "contracts": ContractService(db),
        "projects": ProjectService(db),
        "documents": DocumentService(db),
    }
    app = FastAPI(
        title="Korvetlia Community API (local)",
        version="0.7.0",
        description="API opcional apenas para localhost. O app desktop não depende dela.",
    )
    app.state.db = db
    app.state.services = services

    LOOPBACK = {"127.0.0.1", "::1", "localhost", "testclient", ""}
    locks: dict = {}

    def request_lock() -> asyncio.Lock:
        # Uma conexão SQLite é compartilhada pelos endpoints síncronos (threadpool):
        # serializa as requisições para não intercalar transações.
        loop = asyncio.get_running_loop()
        return locks.setdefault(loop, asyncio.Lock())

    @app.exception_handler(sqlite3.IntegrityError)
    async def integrity_error(_request: Request, exc: sqlite3.IntegrityError):
        return JSONResponse({"detail": f"dados inválidos: {exc}"}, status_code=422)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        """Por padrão só aceita clientes locais; token opcional via KORVETLIA_API_TOKEN."""
        client = request.client.host if request.client else ""
        if client not in LOOPBACK and os.environ.get("KORVETLIA_API_ALLOW_REMOTE") != "1":
            return JSONResponse({"detail": "acesso remoto desabilitado (use 127.0.0.1)"}, status_code=403)
        token = os.environ.get("KORVETLIA_API_TOKEN", "")
        if token and request.url.path != "/health":
            provided = request.headers.get("x-korvetlia-token", "")
            if not hmac.compare_digest(provided, token):
                return JSONResponse({"detail": "token ausente ou inválido"}, status_code=401)
        async with request_lock():
            return await call_next(request)

    @app.get("/health")
    def health():
        return {"status": "ok", "schema_version": db.schema_version(), "integrity": db.integrity_check()}

    @app.get("/dashboard/summary")
    def summary():
        return services["dashboard"].summary()

    @app.get("/parties")
    def parties(search: str = "", kind: str | None = None):
        return services["crm"].list_parties(kind=kind, search=search)

    @app.post("/parties", status_code=201)
    def create_party(body: PartyIn):
        try:
            pid = services["crm"].create_party(body.name, kind=body.kind, document=body.document, email=body.email)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return services["crm"].get_party(pid)

    @app.get("/products")
    def products(search: str = ""):
        return services["catalog"].list_products(search=search)

    @app.get("/finance/entries")
    def entries(direction: str | None = None, status: str | None = None):
        return services["finance"].list_entries(direction=direction, status=status)

    @app.post("/finance/entries", status_code=201)
    def create_entry(body: EntryIn):
        try:
            eid = services["finance"].create_entry(
                body.direction,
                body.amount_cents,
                description=body.description,
                due_date=body.due_date,
                competence_date=body.competence_date,
                party_id=body.party_id,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return services["finance"].get_entry(eid)

    @app.get("/finance/accounts")
    def accounts():
        return services["finance"].list_accounts()

    @app.get("/finance/projection")
    def projection():
        return services["finance"].cashflow_projection()

    @app.get("/library/{kind}")
    def library(kind: str, search: str = "", category: str | None = None):
        if kind not in ("templates", "kits"):
            raise HTTPException(404, "biblioteca inválida (use templates ou kits)")
        return services["library"].list_items(kind, category=category, search=search)

    @app.post("/calculators")
    def calculators(body: CalcIn):
        try:
            if body.kind == "margin":
                result = margin_pct(body.a, body.b)
            elif body.kind == "markup":
                result = markup_pct(body.a, body.b)
            elif body.kind == "break_even":
                result = break_even_units(body.c, body.a, body.b)
            elif body.kind == "financing":
                result = financing_payment(body.a, body.b, int(body.c))
            elif body.kind == "discount":
                result = apply_discount(body.a, body.b)
            elif body.kind == "surcharge":
                result = apply_surcharge(body.a, body.b)
            elif body.kind == "commission":
                result = commission_amount(body.a, body.b)
            elif body.kind == "simple_interest":
                result = simple_interest(body.a, body.b, int(body.c))
            elif body.kind == "compound_interest":
                result = compound_interest(body.a, body.b, int(body.c))
            else:
                raise HTTPException(
                    422,
                    "kind inválido: margin|markup|break_even|financing|discount|surcharge|commission|simple_interest|compound_interest",
                )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"kind": body.kind, "result": str(result)}

    @app.get("/activities")
    def activities(party_id: str | None = None, only_open: bool = False):
        return services["crm"].list_activities(party_id=party_id, only_open=only_open)

    @app.post("/activities", status_code=201)
    def create_activity(body: ActivityIn):
        try:
            aid = services["crm"].log_activity(
                body.title, party_id=body.party_id, kind=body.kind, description=body.description, due_date=body.due_date
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": aid}

    @app.get("/contracts")
    def contracts(status: str | None = None):
        return services["contracts"].list_contracts(status=status)

    @app.post("/contracts", status_code=201)
    def create_contract(body: ContractIn):
        try:
            cid = services["contracts"].create_contract(
                body.title, party_id=body.party_id, amount_cents=body.amount_cents, start_date=body.start_date, end_date=body.end_date
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return services["contracts"].get_contract(cid)

    @app.get("/finance/payment-methods")
    def payment_methods():
        return services["finance"].list_payment_methods()

    @app.post("/finance/recurring", status_code=201)
    def recurring(body: RecurringIn):
        try:
            ids = services["finance"].create_recurring(
                body.direction,
                body.amount_cents,
                body.n,
                body.first_due_date,
                interval_months=body.interval_months,
                description=body.description,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"ids": ids}

    @app.get("/projects")
    def projects(status: str | None = None):
        return services["projects"].list_projects(status=status)

    @app.post("/projects", status_code=201)
    def create_project(body: ProjectIn):
        try:
            pid = services["projects"].create_project(
                body.name,
                party_id=body.party_id,
                budget_cents=body.budget_cents,
                start_date=body.start_date,
                end_date=body.end_date,
                description=body.description,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return services["projects"].get_project(pid)

    @app.post("/projects/{project_id}/tasks", status_code=201)
    def add_project_task(project_id: str, body: ProjectTaskIn):
        try:
            tid = services["projects"].add_task(
                project_id,
                body.title,
                due_date=body.due_date,
                assignee=body.assignee,
                priority=body.priority,
                parent_task_id=body.parent_task_id,
                notes=body.notes,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": tid}

    @app.post("/stock/inventory")
    def inventory(body: InventoryIn):
        try:
            return services["catalog"].inventory_count(body.counts_milli, reason=body.reason)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/finance/entries/{entry_id}/late-charges", status_code=201)
    def late_charges(entry_id: str, body: LateChargesIn):
        try:
            cid = services["finance"].apply_late_charges(
                entry_id, body.today, monthly_rate_pct=body.monthly_rate_pct, fine_pct=body.fine_pct
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"charge_entry_id": cid}

    # -- vendas, compras, pipeline, lotes, documentos, metas e fechamento -------
    @app.get("/sales")
    def sales_list(kind: str | None = None, status: str | None = None):
        return services["sales"].list_sales(kind=kind, status=status)

    @app.post("/sales", status_code=201)
    def sales_create(body: SaleIn):
        try:
            sid = services["sales"].create_sale(
                body.kind,
                body.party_id,
                [it.model_dump() for it in body.items],
                discount_cents=body.discount_cents,
                competence_date=body.competence_date,
                notes=body.notes,
                seller_party_id=body.seller_party_id,
                commission_pct_x100=body.commission_pct_x100,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return services["sales"].get_sale(sid)

    @app.post("/sales/{sale_id}/convert", status_code=201)
    def sales_convert(sale_id: str, body: ConvertIn):
        try:
            new_id_value = services["sales"].convert_sale(sale_id, body.target_kind)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return services["sales"].get_sale(new_id_value)

    @app.post("/sales/{sale_id}/confirm")
    def sales_confirm(sale_id: str, body: ConfirmIn):
        try:
            entry_id = services["sales"].confirm_sale(sale_id, due_date=body.due_date, account_id=body.account_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": sale_id, "entry_id": entry_id}

    @app.get("/purchases")
    def purchases_list(status: str | None = None):
        return services["sales"].list_purchases(status=status)

    @app.post("/purchases", status_code=201)
    def purchases_create(body: PurchaseIn):
        try:
            pid = services["sales"].create_purchase(
                body.supplier_party_id,
                [it.model_dump() for it in body.items],
                discount_cents=body.discount_cents,
                competence_date=body.competence_date,
                notes=body.notes,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return services["sales"].get_purchase(pid)

    @app.post("/purchases/{purchase_id}/confirm")
    def purchases_confirm(purchase_id: str, body: ConfirmIn):
        try:
            entry_id = services["sales"].confirm_purchase(purchase_id, due_date=body.due_date, account_id=body.account_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": purchase_id, "entry_id": entry_id}

    @app.get("/opportunities")
    def opportunities_list(status: str | None = None, stage: str | None = None):
        return services["crm"].list_opportunities(status=status, stage=stage)

    @app.post("/opportunities", status_code=201)
    def opportunities_create(body: OpportunityIn):
        try:
            oid = services["crm"].create_opportunity(
                body.title,
                party_id=body.party_id,
                value_cents=body.value_cents,
                stage=body.stage,
                probability=body.probability,
                expected_close_date=body.expected_close_date,
                source=body.source,
                notes=body.notes,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        row = db.conn.execute("SELECT * FROM opportunities WHERE id=?", (oid,)).fetchone()
        return dict(row) if row else {"id": oid}

    @app.post("/opportunities/{opp_id}/move")
    def opportunities_move(opp_id: str, body: MoveIn):
        try:
            services["crm"].move_opportunity(opp_id, body.stage)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        row = db.conn.execute("SELECT * FROM opportunities WHERE id=?", (opp_id,)).fetchone()
        return dict(row) if row else {"id": opp_id}

    @app.get("/opportunities/{opp_id}/history")
    def opportunities_history(opp_id: str):
        try:
            return services["crm"].opportunity_history(opp_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/stock/lots", status_code=201)
    def stock_lot_create(body: LotIn):
        try:
            lot_id = services["catalog"].receive_lot(
                body.product_id,
                body.lot_code,
                body.qty_milli,
                expires_on=body.expires_on,
                location=body.location,
                unit_cost_cents=body.unit_cost_cents,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": lot_id}

    @app.get("/stock/lots")
    def stock_lots(product_id: str | None = None, only_available: bool = False):
        return services["catalog"].list_lots(product_id=product_id, only_available=only_available)

    @app.post("/stock/lots/{lot_id}/consume")
    def stock_lot_consume(lot_id: str, body: ConsumeLotIn):
        try:
            services["catalog"].consume_lot(lot_id, body.qty_milli, notes=body.notes)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": lot_id, "consumed_milli": body.qty_milli}

    @app.get("/stock/expiring")
    def stock_expiring(today: str, days: int = 30):
        try:
            return services["catalog"].expiring_lots(today, within_days=days)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/documents")
    def documents_list(entity_type: str | None = None, entity_id: str | None = None, search: str = ""):
        return services["documents"].list_documents(entity_type=entity_type, entity_id=entity_id, search=search)

    @app.post("/documents", status_code=201)
    def documents_create(body: DocumentIn):
        try:
            content = base64.b64decode(body.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(422, "content_base64 inválido") from exc
        try:
            doc_id = services["documents"].add_document(
                body.entity_type,
                body.entity_id,
                body.title,
                body.filename,
                content,
                mime=body.mime,
                notes=body.notes,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return services["documents"].get_document(doc_id)

    @app.get("/documents/{doc_id}")
    def documents_get(doc_id: str, include_content: bool = False):
        doc = services["documents"].get_document(doc_id, include_content=include_content)
        if not doc:
            raise HTTPException(404, "documento não encontrado")
        if include_content and doc.get("content") is not None:
            doc["content_base64"] = base64.b64encode(bytes(doc.pop("content"))).decode()
        return doc

    @app.delete("/documents/{doc_id}")
    def documents_delete(doc_id: str):
        try:
            services["documents"].delete_document(doc_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"deleted": doc_id}

    @app.get("/goals")
    def goals_list(period: str | None = None):
        try:
            return services["sales"].list_goals(period)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/goals", status_code=201)
    def goals_set(body: GoalIn):
        try:
            gid = services["sales"].set_goal(body.period, body.target_cents, seller_party_id=body.seller_party_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": gid, "period": body.period, "target_cents": body.target_cents, "seller_party_id": body.seller_party_id}

    @app.get("/goals/progress")
    def goals_progress(period: str, seller_party_id: str | None = None):
        try:
            return services["sales"].goal_progress(period, seller_party_id=seller_party_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/finance/income-statement")
    def finance_income_statement(start_date: str, end_date: str):
        try:
            return services["finance"].income_statement(start_date, end_date)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/finance/closings", status_code=201)
    def finance_closings_create(body: ClosingIn):
        try:
            services["finance"].close_period(body.period, notes=body.notes)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        row = db.conn.execute("SELECT * FROM financial_closings WHERE period=?", (body.period,)).fetchone()
        return dict(row) if row else {"period": body.period}

    @app.get("/finance/closings")
    def finance_closings_list():
        return services["finance"].list_closings()

    @app.post("/finance/closings/{period}/reopen")
    def finance_closings_reopen(period: str, body: ReopenIn):
        try:
            services["finance"].reopen_period(period, reason=body.reason)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"period": period, "reopened": True}

    @app.put("/projects/{project_id}/tasks/{task_id}")
    def project_task_update(project_id: str, task_id: str, body: ProjectTaskUpdateIn):
        task = services["projects"].get_task(task_id)
        if not task or task["project_id"] != project_id:
            raise HTTPException(404, "tarefa não encontrada neste projeto")
        try:
            services["projects"].update_task(task_id, **body.model_dump(exclude_none=True))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return services["projects"].get_task(task_id)

    @app.post("/projects/{project_id}/tasks/{task_id}/complete")
    def project_task_complete(project_id: str, task_id: str, body: TaskDoneIn):
        task = services["projects"].get_task(task_id)
        if not task or task["project_id"] != project_id:
            raise HTTPException(404, "tarefa não encontrada neste projeto")
        try:
            services["projects"].complete_task(task_id, done=body.done)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return services["projects"].get_task(task_id)

    @app.delete("/projects/{project_id}/tasks/{task_id}")
    def project_task_delete(project_id: str, task_id: str):
        task = services["projects"].get_task(task_id)
        if not task or task["project_id"] != project_id:
            raise HTTPException(404, "tarefa não encontrada neste projeto")
        try:
            services["projects"].delete_task(task_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"deleted": task_id}

    return app


def __getattr__(name):  # PEP 562: uvicorn api.app:app cria o app sob demanda (sem abrir banco no import)
    if name == "app":
        return create_app()
    raise AttributeError(name)
