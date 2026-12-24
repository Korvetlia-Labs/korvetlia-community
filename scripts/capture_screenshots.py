# SPDX-License-Identifier: MIT
"""Captura telas reais do aplicativo (requer display X11/Wayland) para documentação visual.

Uso: PYTHONPATH=. python scripts/capture_screenshots.py [destino]
Cria banco temporário com dados de demonstração, abre o app e salva PNGs reais de cada tela.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

DEST = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/screenshots")
DEST.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="korvetlia-shots-"))
os.environ["KORVETLIA_DB"] = str(TMP / "demo.db")

from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402

from app.main import NAV_IDS, KorvetliaApp  # noqa: E402


class CaptureApp(KorvetliaApp):
    def on_start(self):
        super().on_start()
        Window.size = (1280, 800)
        self._seed()
        self._queue = list(NAV_IDS)
        Clock.schedule_once(lambda _dt: self._next(), 1.0)

    def _seed(self):
        s = self.services
        try:
            party = s.crm.create_party("Cliente Demonstração", kind="customer", email="cliente@exemplo.local", city="São Paulo", state="SP")
            supplier = s.crm.create_party("Fornecedor Demonstração", kind="supplier")
            prod = s.catalog.create_product(
                "DEMO-1", "Serviço de Consultoria", price_cents=150000, cost_cents=60000, stock_milli=10000, min_stock_milli=2000
            )
            s.catalog.create_product(
                "DEMO-2", "Produto Físico", price_cents=25000, cost_cents=12000, stock_milli=5000, min_stock_milli=1000
            )
            sale = s.sales.create_sale("sale", party, [{"product_id": prod, "qty_milli": 1000}], competence_date="2026-12-01")
            entry = s.sales.confirm_sale(sale, due_date="2026-12-20")
            if entry:
                s.finance.settle(entry, s.finance.list_accounts()[0]["id"], 50000, occurred_date="2026-12-10")
            s.finance.create_entry(
                "payable", 45000, party_id=supplier, description="Fornecedor demo", due_date="2026-12-28", competence_date="2026-12-05"
            )
            s.crm.create_opportunity(
                "Projeto de Implantação",
                party_id=party,
                value_cents=250000,
                stage="proposal",
                probability=60,
                expected_close_date="2027-01-15",
            )
            s.crm.log_activity("Follow-up proposta", party_id=party, kind="follow_up", due_date="2026-12-28", priority="high")
            s.contracts.create_contract(
                "Contrato de Serviço", party_id=party, amount_cents=150000, start_date="2026-12-01", end_date="2027-12-01"
            )
            proj = s.projects.create_project(
                "Implantação Demo", party_id=party, budget_cents=200000, start_date="2026-12-01", end_date="2027-02-28"
            )
            s.projects.add_task(proj, "Kickoff", due_date="2026-12-15", priority="high")
            s.documents.add_document("party", party, "Contrato assinado", "contrato.txt", b"Documento de demonstracao")
            wh = s.catalog.create_warehouse("Loja Demo", code="LOJA")
            default_wh = s.catalog.list_warehouses()[0]["id"]
            s.catalog.transfer_stock(prod, default_wh, wh, 1000, notes="Transferência demo")
            s.price_tables.create_table("Tabela Demo", default_discount_pct_x100=500)
            s.sales.set_goal("2026-12", 300000)
            if hasattr(s, "support"):
                ticket = s.support.create_ticket(
                    "Dúvida sobre faturamento",
                    party_id=party,
                    description="Cliente solicita segunda via da nota.",
                    priority="high",
                    due_date="2026-12-30",
                )
                s.support.add_interaction(ticket, "Encaminhado ao financeiro.", kind="reply")
                s.support.change_status(ticket, "in_progress")
            if hasattr(s, "automation"):
                s.automation.create_rule("Alertar estoque baixo", "low_stock", "notify")
                s.automation.create_rule("Tarefa de acompanhamento", "upcoming_activities", "create_activity", {"days_ahead": 7})
                s.automation.evaluate_all(today="2026-12-24")
            if hasattr(s, "finance"):
                s.finance.set_budget("2026-12", 300000, notes="Orçamento gerencial de demonstração")
        except Exception as exc:  # dados de demonstração não devem impedir a captura
            print("seed warning:", exc)

    def _next(self):
        if not self._queue:
            self.stop()
            return
        screen_id = self._queue.pop(0)
        try:
            self.root.shell.show(screen_id)
        except Exception as exc:
            print("show warning", screen_id, exc)
        Clock.schedule_once(lambda _dt: self._shot(screen_id), 0.45)

    def _shot(self, screen_id):
        try:
            Window.screenshot(name=str(DEST / f"{screen_id}.png"))
        except Exception as exc:
            print("shot warning", screen_id, exc)
        Clock.schedule_once(lambda _dt: self._next(), 0.25)


if __name__ == "__main__":
    CaptureApp().run()
