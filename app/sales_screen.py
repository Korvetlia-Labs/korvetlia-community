# SPDX-License-Identifier: MIT
"""Tela de vendas/orçamentos/OS com seleção por nome/SKU (sem digitar UUID)."""

from __future__ import annotations

from functools import partial

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.spinner import Spinner

from app.screens import BaseScreen, _btn, _field_label, _input, _label
from app.theme import PRIMARY
from core.domain.money import format_brl, parse_qty_milli


class SalesScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Vendas, orçamentos e ordens de serviço", **kw)
        self.selected_sale = None
        self.party_spin = Spinner(text="(carregando…)", size_hint_y=None, height=40)
        self.prod_spin = Spinner(text="(carregando…)", size_hint_y=None, height=40)
        self.kind_spin = Spinner(text="sale", values=["sale", "quote", "order", "service_order"], size_hint_y=None, height=40)
        self.qty_inp = _input("Quantidade (ex.: 2 ou 1,5)")
        self.due_inp = _input("Vencimento do recebível ao confirmar (AAAA-MM-DD, opcional)")
        self.seller_spin = Spinner(text="(sem vendedor)", size_hint_y=None, height=40)
        self.commission_inp = _input("Comissão do vendedor (%) — ex.: 3")
        for label, w in [
            ("Cliente:", self.party_spin),
            ("Produto/serviço:", self.prod_spin),
            ("Tipo:", self.kind_spin),
        ]:
            row = BoxLayout(spacing=6, size_hint_y=None, height=42)
            row.add_widget(_field_label(label, 0.25))
            row.add_widget(w)
            self.add_widget(row)
        for label, w in [
            ("Qtd:", self.qty_inp),
            ("Vencimento:", self.due_inp),
            ("Vendedor:", self.seller_spin),
            ("Comissão %:", self.commission_inp),
        ]:
            row = BoxLayout(spacing=6, size_hint_y=None, height=42)
            row.add_widget(_field_label(label, 0.25))
            row.add_widget(w)
            self.add_widget(row)
        btns = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns.add_widget(_btn("Atualizar listas", lambda *_: self._reload_lists()))
        btns.add_widget(_btn("Criar rascunho (1 item)", lambda *_: self._create(), primary=True))
        btns.add_widget(_btn("Confirmar venda selecionada", lambda *_: self._confirm()))
        self.add_widget(btns)
        self.msg = _label("", size=13, color=PRIMARY[:3] + (1,))
        self.add_widget(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=2, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        from kivy.uix.scrollview import ScrollView

        scroll = ScrollView()
        scroll.add_widget(self.list_box)
        self.add_widget(scroll)
        self._reload_lists()

    def _reload_lists(self):
        parties = self.app.services.crm.list_parties()
        self._party_by_label = {p["name"]: p["id"] for p in parties}
        labels = list(self._party_by_label) or ["(nenhum cliente — crie em CRM)"]
        self.party_spin.values = labels
        self.party_spin.text = labels[0]
        seller_labels = ["(sem vendedor)", *labels] if parties else ["(sem vendedor)"]
        self.seller_spin.values = seller_labels
        self.seller_spin.text = "(sem vendedor)"
        prods = self.app.services.catalog.list_products()
        self._prod_by_label = {f"{p['sku']} — {p['name']}": p for p in prods}
        plabels = list(self._prod_by_label) or ["(nenhum produto — crie em Produtos)"]
        self.prod_spin.values = plabels
        self.prod_spin.text = plabels[0]
        self._reload_sales()

    def _reload_sales(self):
        self.list_box.clear_widgets()
        for s in self.app.services.sales.list_sales():
            txt = f"{s['number']} — {s['kind']} — {s.get('party_name') or ''} — {format_brl(s['total_cents'])} — {s['status']}"
            self.list_box.add_widget(_btn(txt[:170], partial(lambda *_a, sid=s["id"], t=txt: self._select(sid, t))))

    def _select(self, sid, text):
        self.selected_sale = sid
        self.msg.text = f"Selecionado: {text}"

    def _create(self):
        try:
            prod = self._prod_by_label.get(self.prod_spin.text)
            if not prod:
                raise ValueError("selecione um produto/serviço válido")
            party_id = self._party_by_label.get(self.party_spin.text)
            qty = parse_qty_milli(self.qty_inp.text or "1")
            seller_id = self._party_by_label.get(self.seller_spin.text)
            pct_raw = (self.commission_inp.text or "0").replace(",", ".").strip()
            pct_x100 = int(round(float(pct_raw) * 100)) if pct_raw else 0
            sid = self.app.services.sales.create_sale(
                self.kind_spin.text,
                party_id,
                [{"product_id": prod["id"], "qty_milli": qty, "unit_price_cents": prod["price_cents"]}],
                seller_party_id=seller_id,
                commission_pct_x100=pct_x100,
            )
            self.msg.text = f"Rascunho criado: {sid}. Selecione na lista e confirme."
            self._reload_sales()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _confirm(self):
        if not self.selected_sale:
            self.msg.text = "Selecione uma venda na lista antes de confirmar."
            return
        try:
            entry = self.app.services.sales.confirm_sale(self.selected_sale, due_date=self.due_inp.text.strip())
            self.msg.text = (
                "Confirmada (baixa de estoque + conta a receber gerada)."
                if entry
                else "Confirmada (sem recebível: orçamento/pedido/OS ou já confirmada)."
            )
            self._reload_sales()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
