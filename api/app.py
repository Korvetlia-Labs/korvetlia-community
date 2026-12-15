# SPDX-License-Identifier: MIT
"""API REST local (opcional), vinculada por padrão apenas a 127.0.0.1.

Executar:  uvicorn api.app:app --host 127.0.0.1 --port 8765
Documentação interativa: OpenAPI gerada pelo FastAPI em /docs.
O aplicativo desktop NÃO depende desta API. Sem autenticação remota,
sem telemetria e sem coleta de credenciais de terceiros.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from core.calculations import break_even_units, financing_payment, margin_pct, markup_pct
from core.repositories.database import Database
from core.services import CatalogService, CrmService, DashboardService, FinanceService, LibraryService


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


def create_app(db_path: str | None = None) -> FastAPI:
    path = db_path or os.environ.get("KORVETLIA_DB") or str(Path.home() / ".local" / "share" / "korvetlia-community" / "korvetlia.db")
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = Database(path)
    finance = FinanceService(db)
    services = {
        "crm": CrmService(db),
        "catalog": CatalogService(db),
        "finance": finance,
        "dashboard": DashboardService(db, finance),
        "library": LibraryService(db),
    }
    app = FastAPI(
        title="Korvetlia Community API (local)",
        version="0.1.0",
        description="API opcional apenas para localhost. O app desktop não depende dela.",
    )
    app.state.db = db
    app.state.services = services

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
            else:
                raise HTTPException(422, "kind inválido: margin|markup|break_even|financing")
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"kind": body.kind, "result": str(result)}

    return app


def __getattr__(name):  # PEP 562: uvicorn api.app:app cria o app sob demanda (sem abrir banco no import)
    if name == "app":
        return create_app()
    raise AttributeError(name)
