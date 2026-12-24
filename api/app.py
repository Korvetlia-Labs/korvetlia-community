# SPDX-License-Identifier: MIT
"""API REST local (opcional), vinculada por padrão apenas a 127.0.0.1.

Executar:  uvicorn api.app:app --host 127.0.0.1 --port 8765
Documentação interativa: OpenAPI gerada pelo FastAPI em /docs.
O aplicativo desktop NÃO depende desta API. Sem autenticação remota,
sem telemetria e sem coleta de credenciais de terceiros.
"""

from __future__ import annotations

import asyncio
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
    FinanceService,
    LibraryService,
    ProjectService,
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
    services: dict[str, Any] = {
        "crm": CrmService(db),
        "catalog": CatalogService(db),
        "finance": finance,
        "dashboard": DashboardService(db, finance),
        "library": LibraryService(db),
        "contracts": ContractService(db),
        "projects": ProjectService(db),
    }
    app = FastAPI(
        title="Korvetlia Community API (local)",
        version="0.6.0",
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
            tid = services["projects"].add_task(project_id, body.title, due_date=body.due_date, assignee=body.assignee)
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

    return app


def __getattr__(name):  # PEP 562: uvicorn api.app:app cria o app sob demanda (sem abrir banco no import)
    if name == "app":
        return create_app()
    raise AttributeError(name)
