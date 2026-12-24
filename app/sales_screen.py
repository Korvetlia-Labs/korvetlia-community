# SPDX-License-Identifier: MIT
"""Tela de vendas/orçamentos/OS com seleção por nome/SKU (sem digitar UUID)."""

from __future__ import annotations

from datetime import date
from functools import partial

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout

from app.screens import BaseScreen
from app.theme import CURRENT
from app.ui import ButtonRow, Card, FieldRow, SectionHeader, action_button, message_label, selector, text_input, wrap_label
from core.domain.labels import unique_party_labels as _party_labels
from core.domain.money import format_brl, parse_qty_milli
from core.i18n import choices, enum_label, normalize_choice


class SalesScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Vendas, orçamentos e ordens de serviço", **kw)
        self.selected_sale = None
        self.party_spin = selector(text="(carregando…)", size_hint_y=None, height=dp(40))
        self.prod_spin = selector(text="(carregando…)", size_hint_y=None, height=dp(40))
        self.kind_spin = selector(text=enum_label("sale_kind", "sale"), values=choices("sale_kind"), size_hint_y=None, height=dp(40))
        self.qty_inp = text_input("Quantidade (ex.: 2 ou 1,5)")
        self.due_inp = text_input("Vencimento do recebível ao confirmar (AAAA-MM-DD, opcional)")
        self.seller_spin = selector(text="(sem vendedor)", size_hint_y=None, height=dp(40))
        self.commission_inp = text_input("Comissão do vendedor (%) — ex.: 3")
        for label, w in [
            ("Cliente:", self.party_spin),
            ("Produto/serviço:", self.prod_spin),
            ("Tipo:", self.kind_spin),
            ("Qtd:", self.qty_inp),
            ("Vencimento:", self.due_inp),
            ("Vendedor:", self.seller_spin),
            ("Comissão %:", self.commission_inp),
        ]:
            self.add(FieldRow(label, w, label_share=0.26))
        self.convert_spin = selector(text="Pedido", values=["Pedido", "Venda", "Ordem de serviço"], size_hint_y=None, height=dp(40))
        self.add(FieldRow("Converter em:", self.convert_spin, label_share=0.26))
        self.add(
            ButtonRow(
                action_button("Atualizar listas", lambda *_: self._reload_lists()),
                action_button("Criar rascunho (1 item)", lambda *_: self._create(), primary=True),
                action_button("Confirmar venda selecionada", lambda *_: self._confirm()),
                action_button("Converter selecionado", lambda *_: self._convert()),
                action_button("Cancelar venda selecionada", lambda *_: self._cancel()),
            )
        )
        goal = Card()
        goal.add_widget(SectionHeader("Meta do mês", "Acompanha vendas confirmadas/pagas pela competência."))
        self.goal_period = text_input("AAAA-MM", text=date.today().strftime("%Y-%m"))
        self.goal_target = text_input("Meta (R$)")
        goal.add_widget(FieldRow("Período:", self.goal_period, label_share=0.26))
        goal.add_widget(FieldRow("Meta:", self.goal_target, label_share=0.26))
        goal.add_widget(ButtonRow(action_button("Salvar meta", lambda *_: self._save_goal(), primary=True)))
        self.goal_label = wrap_label("", size=sp(13))
        goal.add_widget(self.goal_label)
        self.add(goal)
        self.msg = message_label()
        self.add(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.add(self.list_box)
        self._reload_lists()

    def on_show(self):
        self._reload_lists()

    def _reload_lists(self):
        parties = self.app.services.crm.list_parties()
        self._party_by_label = _party_labels(parties)
        labels = list(self._party_by_label) or ["(nenhum cliente — crie em CRM)"]
        self.party_spin.values = labels
        if self.party_spin.text not in labels:
            self.party_spin.text = labels[0]
        seller_labels = ["(sem vendedor)", *labels] if parties else ["(sem vendedor)"]
        self.seller_spin.values = seller_labels
        if self.seller_spin.text not in seller_labels:
            self.seller_spin.text = "(sem vendedor)"
        prods = self.app.services.catalog.list_products()
        self._prod_by_label = {f"{p['sku']} — {p['name']}": p for p in prods}
        plabels = list(self._prod_by_label) or ["(nenhum produto — crie em Produtos)"]
        self.prod_spin.values = plabels
        if self.prod_spin.text not in plabels:
            self.prod_spin.text = plabels[0]
        self._reload_sales()

    def _reload_goal(self):
        try:
            prog = self.app.services.sales.goal_progress((self.goal_period.text or "").strip())
            self.goal_label.text = (
                f"Meta {prog['period']}: {format_brl(prog['target_cents'])} · realizado {format_brl(prog['achieved_cents'])} "
                f"({prog['pct']:.2f}%) · falta {format_brl(prog['remaining_cents'])}"
            )
        except Exception as exc:
            self.goal_label.text = f"Meta indisponível: {exc}"

    def _save_goal(self):
        try:
            from core.domain.money import parse_money_cents

            self.app.services.sales.set_goal((self.goal_period.text or "").strip(), parse_money_cents(self.goal_target.text or "0"))
            self.msg.text = "Meta salva."
            self._reload_goal()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _convert(self):
        if not self.selected_sale:
            self.msg.text = "Selecione um documento na lista antes de converter."
            return
        target = {"Pedido": "order", "Venda": "sale", "Ordem de serviço": "service_order"}.get(self.convert_spin.text, "order")
        try:
            new_id_value = self.app.services.sales.convert_sale(self.selected_sale, target)
            self.selected_sale = new_id_value
            self.msg.text = f"Convertido com sucesso: novo documento {new_id_value[:8]}… ({self.convert_spin.text})."
            self._reload_sales()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _reload_sales(self):
        self._reload_goal()
        self.list_box.clear_widgets()
        sales = self.app.services.sales.list_sales()
        if not sales:
            self.list_box.add_widget(wrap_label("Nenhuma venda/orçamento criado.", size=sp(13), color=CURRENT["muted"]))
        for s in sales:
            converted = " · convertido" if s.get("converted_to_id") else ""
            txt = (
                f"{s['number']} — {enum_label('sale_kind', s['kind'])} — {s.get('party_name') or ''} — "
                f"{format_brl(s['total_cents'])} — {enum_label('sale_status', s['status'])}{converted}"
            )
            self.list_box.add_widget(action_button(txt, partial(lambda *_a, sid=s["id"], t=txt: self._select(sid, t))))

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
                normalize_choice("sale_kind", self.kind_spin.text, default="sale"),
                party_id,
                [{"product_id": prod["id"], "qty_milli": qty, "unit_price_cents": prod["price_cents"]}],
                seller_party_id=seller_id,
                commission_pct_x100=pct_x100,
            )
            self.msg.text = f"Rascunho criado: {sid}. Selecione na lista e confirme."
            self._reload_sales()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _cancel(self):
        if not self.selected_sale:
            self.msg.text = "Selecione uma venda na lista antes de cancelar."
            return
        try:
            self.app.services.sales.cancel_sale(self.selected_sale)
            self.msg.text = "Venda cancelada (estoque e recebível revertidos quando aplicável)."
            self.selected_sale = None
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
