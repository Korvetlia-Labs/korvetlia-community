# SPDX-License-Identifier: MIT
"""Tela Comercial: pipeline configurável, tabelas de preço e propostas versionadas."""

from __future__ import annotations

from functools import partial
from pathlib import Path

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
from core.domain.money import format_brl, parse_money_cents, parse_qty_milli


class CommercialScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Comercial — pipeline, preços e propostas", **kw)
        self.selected_table = None
        self.selected_proposal = None
        self._party_by_label: dict[str, str] = {}
        self._prod_by_label: dict[str, str] = {}
        self._opp_by_label: dict[str, str] = {}
        self._table_by_label: dict[str, str] = {}
        self._proposal_by_label: dict[str, str] = {}
        self.msg = message_label()
        self.add(self.msg)
        self._build_pipeline()
        self._build_price_tables()
        self._build_proposals()
        self._reload_lists()

    @staticmethod
    def _box():
        box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        return box

    def _build_pipeline(self):
        card = Card()
        card.add_widget(SectionHeader("Pipeline comercial", "Etapas configuráveis com probabilidade e marcação de ganho/perda."))
        self.stage_name = text_input("Nome da nova etapa")
        self.stage_prob = text_input("Probabilidade 0–100")
        card.add_widget(FieldRow("Etapa:", self.stage_name, label_share=0.26))
        card.add_widget(FieldRow("Prob. %:", self.stage_prob, label_share=0.26))
        card.add_widget(ButtonRow(action_button("Criar etapa", lambda *_: self._create_stage(), primary=True)))
        self.stages_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.stages_label)
        self.add(card)

    def _build_price_tables(self):
        card = Card()
        card.add_widget(SectionHeader("Tabelas de preços", "Preço e desconto por produto; desconto padrão para itens sem regra."))
        self.table_name = text_input("Nome da tabela")
        self.table_discount = text_input("Desconto padrão % (ex.: 5)")
        card.add_widget(FieldRow("Tabela:", self.table_name, label_share=0.26))
        card.add_widget(FieldRow("Desconto %:", self.table_discount, label_share=0.26))
        card.add_widget(ButtonRow(action_button("Criar tabela", lambda *_: self._create_table(), primary=True)))
        self.table_spin = selector(text="(nenhuma tabela)")
        self.pt_prod = selector(text="(carregando…)")
        self.pt_price = text_input("Preço (R$)")
        self.pt_discount = text_input("Desconto % (opcional)")
        card.add_widget(FieldRow("Selecionada:", self.table_spin, label_share=0.26))
        card.add_widget(FieldRow("Produto:", self.pt_prod, label_share=0.26))
        card.add_widget(FieldRow("Preço:", self.pt_price, label_share=0.26))
        card.add_widget(FieldRow("Desconto %:", self.pt_discount, label_share=0.26))
        card.add_widget(ButtonRow(action_button("Salvar item na tabela", lambda *_: self._set_table_item(), primary=True)))
        self.tables_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.tables_label)
        self.add(card)

    def _build_proposals(self):
        card = Card()
        card.add_widget(SectionHeader("Propostas comerciais", "Versões, validade, envio, aceite/conversão em venda e PDF."))
        self.prop_party = selector(text="(carregando…)")
        self.prop_opp = selector(text="(sem oportunidade)", values=["(sem oportunidade)"])
        self.prop_title = text_input("Título da proposta")
        self.prop_prod = selector(text="(carregando…)")
        self.prop_qty = text_input("Quantidade (ex.: 2)")
        self.prop_unit = text_input("Preço unitário (R$) — vazio usa tabela/produto")
        self.prop_valid = text_input("Validade AAAA-MM-DD (opcional)")
        self.prop_discount = text_input("Desconto da proposta (R$)")
        self.prop_notes = text_input("Observações")
        for label, widget in [
            ("Cliente:", self.prop_party),
            ("Oportunidade:", self.prop_opp),
            ("Título:", self.prop_title),
            ("Produto:", self.prop_prod),
            ("Qtd:", self.prop_qty),
            ("Unitário:", self.prop_unit),
            ("Validade:", self.prop_valid),
            ("Desconto:", self.prop_discount),
            ("Notas:", self.prop_notes),
        ]:
            card.add_widget(FieldRow(label, widget, label_share=0.26))
        card.add_widget(
            ButtonRow(
                action_button("Criar proposta", lambda *_: self._create_proposal(), primary=True),
                action_button("Enviar", lambda *_: self._proposal_action("send_proposal")),
                action_button("Aceitar/Converter", lambda *_: self._accept_proposal()),
                action_button("Rejeitar", lambda *_: self._proposal_action("reject_proposal")),
                action_button("Exportar PDF", lambda *_: self._export_pdf()),
            )
        )
        self.proposals_label = wrap_label("", size=sp(12), color=CURRENT["muted"])
        card.add_widget(self.proposals_label)
        self.proposals_box = self._box()
        card.add_widget(self.proposals_box)
        self.add(card)

    def on_show(self):
        self._reload_lists()

    def _reload_lists(self):
        services = self.app.services
        try:
            parties = services.crm.list_parties()
            products = services.catalog.list_products()
            opportunities = services.crm.list_opportunities(status="open")
            tables = services.price_tables.list_tables()
            proposals = services.proposals.list_proposals()
            stages = services.crm.list_stages()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
            return
        self._party_by_label = {f"{p['name']} ({p['id'][:8]})": p["id"] for p in parties}
        p_labels = list(self._party_by_label) or ["(nenhum cliente)"]
        self.prop_party.values = p_labels
        if self.prop_party.text not in p_labels:
            self.prop_party.text = p_labels[0]
        self._prod_by_label = {f"{p['sku']} — {p['name']}": p["id"] for p in products}
        pr_labels = list(self._prod_by_label) or ["(nenhum produto)"]
        for spin in (self.pt_prod, self.prop_prod):
            spin.values = pr_labels
            if spin.text not in pr_labels:
                spin.text = pr_labels[0]
        self._opp_by_label = {"(sem oportunidade)": ""}
        for o in opportunities:
            self._opp_by_label[f"{o['title']} ({o['stage']})"] = o["id"]
        o_labels = list(self._opp_by_label)
        self.prop_opp.values = o_labels
        if self.prop_opp.text not in o_labels:
            self.prop_opp.text = "(sem oportunidade)"
        self._table_by_label = {f"{t['name']} ({t['id'][:8]})": t["id"] for t in tables}
        t_labels = list(self._table_by_label) or ["(nenhuma tabela)"]
        self.table_spin.values = t_labels
        if self.table_spin.text not in t_labels:
            self.table_spin.text = t_labels[0]
        self.stages_label.text = "Etapas: " + "; ".join(
            f"{s['name']} [{s['code']}] {s['probability']}%" + (" (ganho)" if s["is_won"] else " (perda)" if s["is_lost"] else "")
            for s in stages
        )
        table_lines = []
        for t in tables:
            detail = services.price_tables.get_table(t["id"])
            items = ", ".join(f"{i['product_id'][:8]}={format_brl(i['price_cents'])}" for i in detail["items"]) or "sem itens"
            table_lines.append(f"{t['name']}: desconto padrão {t['default_discount_pct_x100'] / 100:.2f}% · {items}")
        self.tables_label.text = "\n".join(table_lines) or "Nenhuma tabela cadastrada."
        self.proposals_box.clear_widgets()
        self._proposal_by_label = {}
        for p in proposals:
            label = f"{p['number']} — {p['title']} — {format_brl(p['total_cents'])} — {p['status']} (v{p['version']})"
            self._proposal_by_label[label] = p["id"]
            mark = "✓ " if self.selected_proposal == p["id"] else ""
            self.proposals_box.add_widget(action_button(mark + label, partial(lambda *_x, pr=p, t=label: self._select_proposal(pr, t))))
        if not proposals:
            self.proposals_box.add_widget(wrap_label("Nenhuma proposta cadastrada.", size=sp(12), color=CURRENT["muted"]))

    def _create_stage(self):
        try:
            prob = int(self.stage_prob.text.strip() or "0")
            self.app.services.crm.create_stage(self.stage_name.text.strip(), probability=prob)
            self.stage_name.text = ""
            self.stage_prob.text = ""
            self.msg.text = "Etapa criada."
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _create_table(self):
        try:
            pct = int(round(float((self.table_discount.text or "0").replace(",", ".")) * 100))
            self.app.services.price_tables.create_table(self.table_name.text.strip(), default_discount_pct_x100=pct)
            self.table_name.text = ""
            self.table_discount.text = ""
            self.msg.text = "Tabela criada."
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _set_table_item(self):
        try:
            table_id = self._table_by_label.get(self.table_spin.text)
            product_id = self._prod_by_label.get(self.pt_prod.text)
            if not table_id:
                raise ValueError("selecione uma tabela")
            if not product_id:
                raise ValueError("selecione um produto")
            price = parse_money_cents(self.pt_price.text)
            pct = int(round(float((self.pt_discount.text or "0").replace(",", ".")) * 100))
            self.app.services.price_tables.set_item(table_id, product_id, price, discount_pct_x100=pct)
            self.pt_price.text = ""
            self.pt_discount.text = ""
            self.msg.text = "Item da tabela salvo."
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _create_proposal(self):
        try:
            party_id = self._party_by_label.get(self.prop_party.text)
            product_id = self._prod_by_label.get(self.prop_prod.text)
            if not party_id:
                raise ValueError("selecione um cliente")
            if not product_id:
                raise ValueError("selecione um produto")
            qty = parse_qty_milli(self.prop_qty.text or "1")
            item = {"product_id": product_id, "qty_milli": qty}
            if self.prop_unit.text.strip():
                item["unit_price_cents"] = parse_money_cents(self.prop_unit.text)
            table_id = self._table_by_label.get(self.table_spin.text)
            discount = parse_money_cents(self.prop_discount.text or "0")
            pid = self.app.services.proposals.create_proposal(
                self.prop_title.text.strip(),
                party_id,
                [item],
                opportunity_id=self._opp_by_label.get(self.prop_opp.text) or None,
                valid_until=self.prop_valid.text.strip(),
                discount_cents=discount,
                price_table_id=table_id,
                notes=self.prop_notes.text.strip(),
            )
            self.selected_proposal = pid
            self.msg.text = "Proposta criada."
            self.prop_title.text = ""
            self.prop_qty.text = ""
            self.prop_unit.text = ""
            self.prop_discount.text = ""
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _select_proposal(self, proposal, label):
        self.selected_proposal = proposal["id"]
        self.msg.text = f"Proposta selecionada: {label}"
        self._reload_lists()

    def _proposal_action(self, action_name):
        if not self.selected_proposal:
            self.msg.text = "Selecione uma proposta primeiro."
            return
        try:
            getattr(self.app.services.proposals, action_name)(self.selected_proposal)
            self.msg.text = "Proposta atualizada."
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _accept_proposal(self):
        if not self.selected_proposal:
            self.msg.text = "Selecione uma proposta primeiro."
            return
        try:
            sale_id = self.app.services.proposals.accept_proposal(self.selected_proposal)
            self.msg.text = f"Proposta aceita e convertida em venda ({sale_id[:8]}…)."
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _export_pdf(self):
        if not self.selected_proposal:
            self.msg.text = "Selecione uma proposta primeiro."
            return
        try:
            dest = Path(self.app.default_export_dir) / "proposals"
            path = self.app.services.proposals.export_proposal_pdf(self.selected_proposal, dest)
            self.msg.text = f"PDF exportado: {path}"
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
