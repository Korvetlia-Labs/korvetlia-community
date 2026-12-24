# SPDX-License-Identifier: MIT
"""Telas de depósitos/transferências e compras avançadas (requisição → cotação → recebimento)."""

from __future__ import annotations

from functools import partial

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout

from app.screens import BaseScreen
from app.theme import CURRENT
from app.ui import (
    ButtonRow,
    Card,
    FieldRow,
    SectionHeader,
    action_button,
    message_label,
    selector,
    text_input,
    wrap_label,
)
from core.domain.money import format_brl, format_qty, parse_money_cents, parse_qty_milli


class WarehousesScreen(BaseScreen):
    """Depósitos/locais: cadastro, saldo por depósito e transferências internas neutras."""

    def __init__(self, app, **kw):
        super().__init__(app, "Depósitos e transferências", **kw)
        self._wh_by_label: dict[str, str] = {}
        self._prod_by_label: dict[str, str] = {}
        self.msg = message_label()
        self.add(self.msg)
        card = Card()
        card.add_widget(SectionHeader("Novo depósito", "Nome e código únicos por empresa."))
        self.wh_name = text_input("Nome do depósito")
        self.wh_code = text_input("Código (opcional)")
        self.wh_address = text_input("Endereço (opcional)")
        card.add_widget(FieldRow("Nome:", self.wh_name, label_share=0.26))
        card.add_widget(FieldRow("Código:", self.wh_code, label_share=0.26))
        card.add_widget(FieldRow("Endereço:", self.wh_address, label_share=0.26))
        card.add_widget(ButtonRow(action_button("Criar depósito", lambda *_: self._create(), primary=True)))
        self.add(card)
        transfer = Card()
        transfer.add_widget(SectionHeader("Transferência entre depósitos", "O estoque total do produto não muda."))
        self.prod_spin = selector(text="(carregando…)")
        self.from_spin = selector(text="(carregando…)")
        self.to_spin = selector(text="(carregando…)")
        self.qty_inp = text_input("Quantidade (ex.: 2 ou 1,5)")
        self.notes_inp = text_input("Observações (opcional)")
        transfer.add_widget(FieldRow("Produto:", self.prod_spin, label_share=0.26))
        transfer.add_widget(FieldRow("De:", self.from_spin, label_share=0.26))
        transfer.add_widget(FieldRow("Para:", self.to_spin, label_share=0.26))
        transfer.add_widget(FieldRow("Qtd:", self.qty_inp, label_share=0.26))
        transfer.add_widget(FieldRow("Notas:", self.notes_inp, label_share=0.26))
        transfer.add_widget(
            ButtonRow(
                action_button("Atualizar", lambda *_: self._reload_lists()),
                action_button("Transferir", lambda *_: self._transfer(), primary=True),
            )
        )
        self.add(transfer)
        self.stock_label = wrap_label("", size=sp(13))
        self.add(self.stock_label)
        self.transfers_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        self.add(self.transfers_label)
        self._reload_lists()

    def on_show(self):
        self._reload_lists()

    def _reload_lists(self):
        catalog = self.app.services.catalog
        try:
            warehouses = catalog.list_warehouses()
            products = catalog.list_products(kind="product")
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
            return
        self._wh_by_label = {f"{w['name']} [{w['code'] or w['id'][:8]}]": w["id"] for w in warehouses}
        wh_labels = list(self._wh_by_label) or ["(nenhum depósito)"]
        for spin in (self.from_spin, self.to_spin):
            spin.values = wh_labels
            if spin.text not in wh_labels:
                spin.text = wh_labels[0]
        self._prod_by_label = {f"{p['sku']} — {p['name']}": p["id"] for p in products}
        p_labels = list(self._prod_by_label) or ["(nenhum produto)"]
        self.prod_spin.values = p_labels
        if self.prod_spin.text not in p_labels:
            self.prod_spin.text = p_labels[0]
        self._reload_data()

    def _reload_data(self):
        catalog = self.app.services.catalog
        product_id = self._prod_by_label.get(self.prod_spin.text)
        try:
            rows = catalog.warehouse_stock(product_id=product_id) if product_id else catalog.warehouse_stock()
            if rows:
                lines = [f"{r['warehouse_name']}: {r['product_name']} ({r['sku']}) — {format_qty(r['qty_milli'])}" for r in rows[:40]]
                self.stock_label.text = "Saldo por depósito:\n" + "\n".join(lines)
            else:
                self.stock_label.text = "Sem saldo nos depósitos para o filtro."
            transfers = catalog.list_transfers(product_id=product_id, limit=20) if product_id else catalog.list_transfers(limit=20)
            if transfers:
                self.transfers_label.text = "Transferências recentes:\n" + "\n".join(
                    f"{t['created_at']} · {t['product_name']}: {t['from_warehouse_name']} → {t['to_warehouse_name']} "
                    f"({format_qty(t['qty_milli'])})"
                    for t in transfers
                )
            else:
                self.transfers_label.text = "Nenhuma transferência registrada."
        except Exception as exc:
            self.stock_label.text = f"Saldo/transferências indisponíveis: {exc}"

    def _create(self):
        try:
            self.app.services.catalog.create_warehouse(
                self.wh_name.text.strip(), code=self.wh_code.text.strip(), address=self.wh_address.text.strip()
            )
            self.wh_name.text = ""
            self.wh_code.text = ""
            self.wh_address.text = ""
            self.msg.text = "Depósito criado."
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _transfer(self):
        try:
            product_id = self._prod_by_label.get(self.prod_spin.text)
            from_id = self._wh_by_label.get(self.from_spin.text)
            to_id = self._wh_by_label.get(self.to_spin.text)
            if not product_id:
                raise ValueError("selecione um produto válido")
            if not from_id or not to_id:
                raise ValueError("selecione os depósitos de origem e destino")
            qty = parse_qty_milli(self.qty_inp.text)
            self.app.services.catalog.transfer_stock(product_id, from_id, to_id, qty, notes=self.notes_inp.text.strip())
            self.qty_inp.text = ""
            self.notes_inp.text = ""
            self.msg.text = "Transferência realizada (estoque total inalterado)."
            self._reload_data()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"


class PurchaseAdvancedScreen(BaseScreen):
    """Fluxo visual de compras: requisição, cotações, comparação, seleção e recebimento parcial."""

    def __init__(self, app, **kw):
        super().__init__(app, "Compras avançadas", **kw)
        self.selected_request = None
        self.selected_quote = None
        self.selected_purchase = None
        self._prod_by_label: dict[str, str] = {}
        self._supplier_by_label: dict[str, str] = {}
        self._req_by_label: dict[str, str] = {}
        self._quote_by_label: dict[str, str] = {}
        self._purchase_by_label: dict[str, str] = {}
        self._item_by_label: dict[str, str] = {}
        self.msg = message_label()
        self.add(self.msg)
        self._build_requests()
        self._build_quotes()
        self._build_receipts()
        self._reload_lists()

    def _build_requests(self):
        card = Card()
        card.add_widget(SectionHeader("Requisições de compra", "Rascunho → submetida → aprovada/rejeitada."))
        self.req_prod = selector(text="(carregando…)")
        self.req_desc = text_input("Descrição do item (opcional se houver produto)")
        self.req_qty = text_input("Quantidade (ex.: 2)")
        self.req_cost = text_input("Custo estimado unitário (R$)")
        card.add_widget(FieldRow("Produto:", self.req_prod, label_share=0.26))
        card.add_widget(FieldRow("Descrição:", self.req_desc, label_share=0.26))
        card.add_widget(FieldRow("Qtd:", self.req_qty, label_share=0.26))
        card.add_widget(FieldRow("Estimado:", self.req_cost, label_share=0.26))
        card.add_widget(
            ButtonRow(
                action_button("Criar requisição", lambda *_: self._create_request(), primary=True),
                action_button("Atualizar", lambda *_: self._reload_lists()),
            )
        )
        card.add_widget(
            ButtonRow(
                action_button("Submeter", lambda *_: self._request_action("submit_request")),
                action_button("Aprovar", lambda *_: self._request_action("approve_request")),
                action_button("Rejeitar", lambda *_: self._request_action("reject_request")),
                action_button("Cancelar", lambda *_: self._request_action("cancel_request")),
            )
        )
        self.requests_label = wrap_label("", size=sp(12), color=CURRENT["muted"])
        card.add_widget(self.requests_label)
        self.requests_box = self._box()
        card.add_widget(self.requests_box)
        self.add(card)

    def _build_quotes(self):
        card = Card()
        card.add_widget(SectionHeader("Cotações e comparação", "Selecione uma requisição aprovada; a melhor cotação fica destacada."))
        self.supplier_spin = selector(text="(carregando…)")
        self.quote_prod = selector(text="(carregando…)")
        self.quote_qty = text_input("Quantidade (ex.: 2)")
        self.quote_cost = text_input("Custo unitário (R$)")
        self.quote_valid = text_input("Validade AAAA-MM-DD (opcional)")
        self.quote_days = text_input("Prazo de entrega em dias (opcional)")
        card.add_widget(FieldRow("Fornecedor:", self.supplier_spin, label_share=0.26))
        card.add_widget(FieldRow("Produto:", self.quote_prod, label_share=0.26))
        card.add_widget(FieldRow("Qtd:", self.quote_qty, label_share=0.26))
        card.add_widget(FieldRow("Custo unit.:", self.quote_cost, label_share=0.26))
        card.add_widget(FieldRow("Validade:", self.quote_valid, label_share=0.26))
        card.add_widget(FieldRow("Prazo dias:", self.quote_days, label_share=0.26))
        card.add_widget(
            ButtonRow(
                action_button("Criar cotação", lambda *_: self._create_quote(), primary=True),
                action_button("Selecionar melhor cotação", lambda *_: self._select_quote()),
                action_button("Rejeitar cotação", lambda *_: self._reject_quote()),
            )
        )
        self.compare_label = wrap_label("", size=sp(13))
        card.add_widget(self.compare_label)
        self.quotes_box = self._box()
        card.add_widget(self.quotes_box)
        self.add(card)

    def _build_receipts(self):
        card = Card()
        card.add_widget(SectionHeader("Recebimento de compras", "Cada nota dá entrada no depósito principal e atualiza o custo médio."))
        self.purchases_box = self._box()
        card.add_widget(self.purchases_box)
        self.progress_label = wrap_label("", size=sp(13))
        card.add_widget(self.progress_label)
        self.item_spin = selector(text="(selecione uma compra)")
        self.recv_qty = text_input("Quantidade recebida")
        self.recv_date = text_input("Data do recebimento AAAA-MM-DD (opcional)")
        self.recv_notes = text_input("Observações (opcional)")
        card.add_widget(FieldRow("Item:", self.item_spin, label_share=0.26))
        card.add_widget(FieldRow("Qtd recebida:", self.recv_qty, label_share=0.26))
        card.add_widget(FieldRow("Data:", self.recv_date, label_share=0.26))
        card.add_widget(FieldRow("Notas:", self.recv_notes, label_share=0.26))
        card.add_widget(ButtonRow(action_button("Registrar recebimento", lambda *_: self._receive(), primary=True)))
        self.receipts_label = wrap_label("", size=sp(12), color=CURRENT["muted"])
        card.add_widget(self.receipts_label)
        self.add(card)

    @staticmethod
    def _box():
        box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        return box

    def on_show(self):
        self._reload_lists()

    def _reload_lists(self):
        services = self.app.services
        try:
            products = services.catalog.list_products()
            suppliers = services.crm.list_parties(kind="supplier")
            requests = services.purchases.list_requests()
            purchases = services.sales.list_purchases(status="draft")
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
            return
        self._prod_by_label = {f"{p['sku']} — {p['name']}": p["id"] for p in products}
        p_labels = list(self._prod_by_label) or ["(nenhum produto)"]
        for spin in (self.req_prod, self.quote_prod):
            spin.values = p_labels
            if spin.text not in p_labels:
                spin.text = p_labels[0]
        self._supplier_by_label = {f"{s['name']} ({s['id'][:8]})": s["id"] for s in suppliers}
        s_labels = list(self._supplier_by_label) or ["(nenhum fornecedor — crie em CRM)"]
        self.supplier_spin.values = s_labels
        if self.supplier_spin.text not in s_labels:
            self.supplier_spin.text = s_labels[0]
        self.requests_box.clear_widgets()
        self._req_by_label = {}
        for r in requests:
            label = f"{r['number']} — {r['requester'] or 'sem solicitante'} — {r['status']}"
            self._req_by_label[label] = r["id"]
            mark = "✓ " if self.selected_request == r["id"] else ""
            self.requests_box.add_widget(
                action_button(mark + label + "  (selecionar)", partial(lambda *_x, r=r, lbl=label: self._select_request(r, lbl)))
            )
        if not requests:
            self.requests_box.add_widget(wrap_label("Nenhuma requisição cadastrada.", size=sp(12), color=CURRENT["muted"]))
        self.requests_label.text = (
            f"Selecionada: {self.requests_label.text.split(':', 1)[1].strip()}"
            if self.selected_request and ":" in self.requests_label.text
            else "Clique em uma requisição para operar."
        )
        self.purchases_box.clear_widgets()
        self._purchase_by_label = {}
        for p in purchases:
            label = f"{p['number']} — {p.get('supplier_name') or 'sem fornecedor'} — {format_brl(p['total_cents'])}"
            self._purchase_by_label[label] = p["id"]
            mark = "✓ " if self.selected_purchase == p["id"] else ""
            self.purchases_box.add_widget(
                action_button(mark + label + "  (selecionar)", partial(lambda *_x, pid=p["id"], t=label: self._select_purchase(pid, t)))
            )
        if not purchases:
            self.purchases_box.add_widget(
                wrap_label("Nenhuma compra em rascunho/recebimento parcial.", size=sp(12), color=CURRENT["muted"])
            )
        self._reload_quotes()
        self._reload_progress()

    def _reload_quotes(self):
        self.quotes_box.clear_widgets()
        self._quote_by_label = {}
        if not self.selected_request:
            self.compare_label.text = "Selecione uma requisição para ver/criar cotações."
            return
        try:
            quotes = self.app.services.purchases.list_quotes(self.selected_request)
            comp = self.app.services.purchases.compare_quotes(self.selected_request)
        except Exception as exc:
            self.compare_label.text = f"Cotações indisponíveis: {exc}"
            return
        if comp:
            lines = [
                f"{'★ ' if c['is_best'] else ''}{c['number']} — {c['supplier_name']}: {format_brl(c['total_cents'])} · "
                f"prazo {c['delivery_days']}d" + (" · VENCIDA" if c["expired"] else "")
                for c in comp
            ]
            self.compare_label.text = "Comparação (menor total primeiro):\n" + "\n".join(lines)
        else:
            self.compare_label.text = "Nenhuma cotação submetida para comparação."
        for q in quotes:
            label = f"{q['number']} — {format_brl(q['total_cents'])} — {q['status']}"
            self._quote_by_label[label] = q["id"]
            mark = "✓ " if self.selected_quote == q["id"] else ""
            self.quotes_box.add_widget(action_button(mark + label, partial(lambda *_x, q=q, t=label: self._select_quote_row(q, t))))

    def _reload_progress(self):
        self.item_spin.values = ["(selecione uma compra)"]
        self.item_spin.text = "(selecione uma compra)"
        self._item_by_label = {}
        if not self.selected_purchase:
            self.progress_label.text = "Selecione uma compra para receber."
            self.receipts_label.text = ""
            return
        try:
            prog = self.app.services.purchases.receipt_progress(self.selected_purchase)
            receipts = self.app.services.purchases.list_receipts(self.selected_purchase)
        except Exception as exc:
            self.progress_label.text = f"Progresso indisponível: {exc}"
            return
        if not prog:
            self.progress_label.text = "Compra não encontrada."
            return
        lines = [f"{prog['number']} — status: {prog['status']}"]
        labels = []
        for it in prog["items"]:
            lines.append(
                f"  {it['description']}: pedido {format_qty(it['ordered_milli'])} · recebido {format_qty(it['received_milli'])} "
                f"· pendente {format_qty(it['pending_milli'])}"
            )
            if it["pending_milli"] > 0:
                label = f"{it['description']} — pendente {format_qty(it['pending_milli'])}"
                self._item_by_label[label] = it["purchase_item_id"]
                labels.append(label)
        self.progress_label.text = "\n".join(lines)
        if labels:
            self.item_spin.values = labels
            self.item_spin.text = labels[0]
        if receipts:
            self.receipts_label.text = "Notas de recebimento: " + "; ".join(f"{r['number']} ({r['received_date']})" for r in receipts)
        else:
            self.receipts_label.text = "Nenhuma nota de recebimento ainda."

    # -- ações: requisições -----------------------------------------------------
    def _create_request(self):
        try:
            product_id = self._prod_by_label.get(self.req_prod.text)
            if not product_id:
                raise ValueError("selecione um produto válido")
            qty = parse_qty_milli(self.req_qty.text or "1")
            est = parse_money_cents(self.req_cost.text or "0")
            rid = self.app.services.purchases.create_request(
                [{"product_id": product_id, "description": self.req_desc.text.strip(), "qty_milli": qty, "estimated_unit_cost_cents": est}],
                requester="",
                notes="",
            )
            self.msg.text = f"Requisição criada ({rid[:8]}…)."
            self.req_desc.text = ""
            self.req_qty.text = ""
            self.req_cost.text = ""
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _select_request(self, request, label):
        self.selected_request = request["id"]
        self.selected_quote = None
        self.requests_label.text = f"Selecionada: {label}"
        self.msg.text = f"Requisição selecionada: {label}"
        self._reload_quotes()

    def _request_action(self, action_name):
        if not self.selected_request:
            self.msg.text = "Selecione uma requisição primeiro."
            return
        try:
            action = getattr(self.app.services.purchases, action_name)
            action(self.selected_request)
            self.msg.text = "Requisição atualizada."
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    # -- ações: cotações --------------------------------------------------------
    def _create_quote(self):
        if not self.selected_request:
            self.msg.text = "Selecione uma requisição primeiro."
            return
        try:
            supplier_id = self._supplier_by_label.get(self.supplier_spin.text)
            product_id = self._prod_by_label.get(self.quote_prod.text)
            if not supplier_id:
                raise ValueError("selecione um fornecedor válido")
            if not product_id:
                raise ValueError("selecione um produto válido")
            qty = parse_qty_milli(self.quote_qty.text or "1")
            unit = parse_money_cents(self.quote_cost.text or "0")
            days = int(self.quote_days.text.strip() or "0")
            qid = self.app.services.purchases.create_quote(
                self.selected_request,
                supplier_id,
                [{"product_id": product_id, "qty_milli": qty, "unit_cost_cents": unit}],
                valid_until=self.quote_valid.text.strip(),
                delivery_days=days,
            )
            self.msg.text = f"Cotação criada ({qid[:8]}…)."
            self.quote_qty.text = ""
            self.quote_cost.text = ""
            self._reload_quotes()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _select_quote_row(self, quote, label):
        self.selected_quote = quote["id"]
        self.msg.text = f"Cotação selecionada: {label}"
        self._reload_quotes()

    def _select_quote(self):
        if not self.selected_quote:
            self.msg.text = "Selecione uma cotação na lista primeiro."
            return
        try:
            purchase_id = self.app.services.purchases.select_quote(self.selected_quote)
            self.selected_quote = None
            self.selected_purchase = purchase_id
            self.msg.text = "Cotação selecionada: pedido de compra criado em rascunho."
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _reject_quote(self):
        if not self.selected_quote:
            self.msg.text = "Selecione uma cotação na lista primeiro."
            return
        try:
            self.app.services.purchases.reject_quote(self.selected_quote)
            self.selected_quote = None
            self.msg.text = "Cotação rejeitada."
            self._reload_quotes()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    # -- ações: recebimento -----------------------------------------------------
    def _select_purchase(self, purchase_id, label):
        self.selected_purchase = purchase_id
        self.msg.text = f"Compra selecionada: {label}"
        self._reload_lists()

    def _receive(self):
        if not self.selected_purchase:
            self.msg.text = "Selecione uma compra primeiro."
            return
        try:
            item_id = self._item_by_label.get(self.item_spin.text)
            if not item_id:
                raise ValueError("selecione um item pendente")
            qty = parse_qty_milli(self.recv_qty.text)
            result = self.app.services.purchases.receive_purchase(
                self.selected_purchase,
                [{"purchase_item_id": item_id, "qty_milli": qty}],
                received_date=self.recv_date.text.strip(),
                notes=self.recv_notes.text.strip(),
            )
            self.recv_qty.text = ""
            self.recv_notes.text = ""
            self.msg.text = (
                f"Recebimento {result['number']} registrado; compra concluída e pagável gerado."
                if result["complete"]
                else f"Recebimento {result['number']} registrado (parcial)."
            )
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
