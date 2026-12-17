# SPDX-License-Identifier: MIT
"""Telas complementares: compras, oportunidades (pipeline) e contas/transferências."""

from __future__ import annotations

from functools import partial

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout

from app.crm_screens import _row
from app.screens import BaseScreen
from app.theme import CURRENT
from app.ui import ButtonRow, FieldRow, action_button, message_label, selector, text_input, wrap_label
from core.domain.labels import unique_party_labels as _party_labels
from core.domain.money import format_brl, parse_money_cents, parse_qty_milli
from core.i18n import choices, enum_label, normalize_choice


class PurchasesScreen(BaseScreen):
    """Compra de fornecedor: rascunho, confirmação (estoque + conta a pagar)."""

    def __init__(self, app, **kw):
        super().__init__(app, "Compras e entrada de estoque", **kw)
        self.selected = None
        self.supplier_spin = selector(text="(nenhum fornecedor)")
        self.prod_spin = selector(text="(nenhum produto)")
        self.qty_inp = text_input("Quantidade (ex.: 2 ou 1,5)")
        self.cost_inp = text_input("Custo unitário (R$)")
        self.due_inp = text_input("Vencimento do pagável (AAAA-MM-DD, opcional)")
        self.add(_row("Fornecedor:", self.supplier_spin))
        self.add(_row("Produto:", self.prod_spin))
        self.add(_row("Qtd:", self.qty_inp))
        self.add(_row("Custo un.:", self.cost_inp))
        self.add(_row("Vencimento:", self.due_inp))
        self.add(
            ButtonRow(
                action_button("Criar compra (1 item)", lambda *_: self._create(), primary=True),
                action_button("Confirmar selecionada", lambda *_: self._confirm()),
                action_button("Cancelar compra selecionada", lambda *_: self._cancel()),
                action_button("Atualizar listas", lambda *_: self._reload()),
            )
        )
        self.msg = message_label()
        self.add(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.add(self.list_box)
        self._reload()

    def on_show(self):
        self._reload()

    def _reload(self):
        self._party_by_label = _party_labels(self.app.services.crm.list_parties())
        labels = list(self._party_by_label) or ["(nenhum fornecedor)"]
        self.supplier_spin.values = labels
        if self.supplier_spin.text not in labels:
            self.supplier_spin.text = labels[0]
        self._prod_by_label = {f"{p['sku']} — {p['name']}": p for p in self.app.services.catalog.list_products()}
        plabels = list(self._prod_by_label) or ["(nenhum produto)"]
        self.prod_spin.values = plabels
        if self.prod_spin.text not in plabels:
            self.prod_spin.text = plabels[0]
        self.list_box.clear_widgets()
        purchases = self.app.services.sales.list_purchases()
        if not purchases:
            self.list_box.add_widget(wrap_label("Nenhuma compra registrada.", size=sp(13), color=CURRENT["muted"]))
        for pu in purchases:
            text = (
                f"{pu['number']} — {pu.get('supplier_name') or 'sem fornecedor'} — "
                f"{format_brl(pu['total_cents'])} — {enum_label('purchase_status', pu['status'])}"
            )
            self.list_box.add_widget(action_button(text, partial(lambda *_a, pid=pu["id"], t=text: self._select(pid, t))))

    def _select(self, pid, text):
        self.selected = pid
        self.msg.text = f"Selecionada: {text}"

    def _create(self):
        try:
            prod = self._prod_by_label.get(self.prod_spin.text)
            if not prod:
                raise ValueError("selecione um produto válido")
            supplier_id = self._party_by_label.get(self.supplier_spin.text)
            cost = parse_money_cents(self.cost_inp.text) if self.cost_inp.text.strip() else prod["cost_cents"]
            pid = self.app.services.sales.create_purchase(
                supplier_id,
                [
                    {
                        "product_id": prod["id"],
                        "qty_milli": parse_qty_milli(self.qty_inp.text or "1"),
                        "unit_cost_cents": cost,
                    }
                ],
            )
            self.selected = pid
            self.msg.text = "Compra criada. Selecione na lista e confirme."
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _confirm(self):
        if not self.selected:
            self.msg.text = "Selecione uma compra na lista primeiro."
            return
        try:
            entry = self.app.services.sales.confirm_purchase(self.selected, due_date=self.due_inp.text.strip())
            self.msg.text = (
                "Confirmada (estoque de entrada + conta a pagar gerada)."
                if entry
                else "Confirmada (sem pagável: já confirmada ou total zero)."
            )
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _cancel(self):
        if not self.selected:
            self.msg.text = "Selecione uma compra na lista antes de cancelar."
            return
        try:
            self.app.services.sales.cancel_purchase(self.selected)
            self.msg.text = "Compra cancelada (estoque e pagável revertidos quando aplicável)."
            self.selected = None
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"


class OpportunitiesScreen(BaseScreen):
    """Pipeline de oportunidades do CRM."""

    STAGES = ["qualification", "proposal", "negotiation", "won", "lost"]

    def __init__(self, app, **kw):
        super().__init__(app, "Oportunidades e pipeline de vendas", **kw)
        self.selected = None
        self.party_spin = selector(text="(sem cliente)")
        self.title_inp = text_input("Título da oportunidade")
        self.value_inp = text_input("Valor (R$)")
        stage_labels = choices("opportunity_stage")
        self.stage_spin = selector(text=stage_labels[0], values=stage_labels)
        self.move_spin = selector(text=stage_labels[0], values=stage_labels)
        self.add(_row("Cliente:", self.party_spin))
        self.add(_row("Título:", self.title_inp))
        self.add(_row("Valor:", self.value_inp))
        self.add(_row("Etapa:", self.stage_spin))
        self.add(action_button("Criar oportunidade", lambda *_: self._create(), primary=True))
        self.summary = wrap_label("", size=sp(13), color=CURRENT["muted"])
        self.add(self.summary)
        self.add(_row("Mover para:", self.move_spin))
        self.add(action_button("Mover selecionada de etapa", lambda *_: self._move()))
        self.msg = message_label()
        self.add(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.add(self.list_box)
        self._reload()

    def on_show(self):
        self._reload()

    def _reload(self):
        self._party_by_label = _party_labels(self.app.services.crm.list_parties())
        labels = ["(sem cliente)", *self._party_by_label]
        self.party_spin.values = labels
        if self.party_spin.text not in labels:
            self.party_spin.text = labels[0]
        s = self.app.services.crm.pipeline_summary()
        self.summary.text = (
            f"Em aberto: {format_brl(s['open_value_cents'])} · ganhas: {s['won_count']} · "
            f"perdidas: {s['lost_count']} · taxa de ganho: {s['win_rate_pct']}%"
        )
        self.list_box.clear_widgets()
        opps = self.app.services.crm.list_opportunities()
        if not opps:
            self.list_box.add_widget(wrap_label("Nenhuma oportunidade cadastrada.", size=sp(13), color=CURRENT["muted"]))
        for o in opps:
            text = (
                f"{o['title']} — {o.get('party_name') or 'sem cliente'} — "
                f"{format_brl(o['value_cents'])} — {enum_label('opportunity_stage', o['stage'])}"
                f" ({enum_label('opportunity_status', o['status'])})"
            )
            self.list_box.add_widget(action_button(text, partial(lambda *_a, oid=o["id"], t=text: self._select(oid, t))))

    def _select(self, oid, text):
        self.selected = oid
        self.msg.text = f"Selecionada: {text}"

    def _create(self):
        try:
            party_id = self._party_by_label.get(self.party_spin.text)
            oid = self.app.services.crm.create_opportunity(
                self.title_inp.text.strip(),
                party_id=party_id,
                value_cents=parse_money_cents(self.value_inp.text or "0"),
                stage=normalize_choice("opportunity_stage", self.stage_spin.text, default="qualification"),
            )
            self.selected = oid
            self.msg.text = "Oportunidade criada."
            self.title_inp.text = ""
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _move(self):
        if not self.selected:
            self.msg.text = "Selecione uma oportunidade na lista primeiro."
            return
        try:
            stage = normalize_choice("opportunity_stage", self.move_spin.text, default="qualification")
            self.app.services.crm.move_opportunity(self.selected, stage)
            self.msg.text = f"Etapa atualizada: {enum_label('opportunity_stage', stage)}"
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"


class AccountsScreen(BaseScreen):
    """Contas financeiras e transferências entre contas próprias."""

    KINDS = ["bank", "cash", "credit", "investment", "other"]

    def __init__(self, app, **kw):
        super().__init__(app, "Contas financeiras e transferências", **kw)
        self.name_inp = text_input("Nome da nova conta (ex.: Caixa)")
        self.kind_spin = selector(text=enum_label("account_kind", self.KINDS[0]), values=choices("account_kind"))
        self.opening_inp = text_input("Saldo inicial (R$)")
        self.add(FieldRow("Nome:", self.name_inp))
        self.add(FieldRow("Tipo:", self.kind_spin))
        self.add(FieldRow("Saldo inicial:", self.opening_inp))
        self.add(action_button("Criar conta", lambda *_: self._create(), primary=True))
        self.from_spin = selector(text="(origem)")
        self.to_spin = selector(text="(destino)")
        self.amount_inp = text_input("Valor da transferência (R$)")
        self.date_inp = text_input("Data AAAA-MM-DD (opcional)")
        self.desc_inp = text_input("Descrição (opcional)")
        self.add(_row("De:", self.from_spin))
        self.add(_row("Para:", self.to_spin))
        self.add(_row("Valor:", self.amount_inp))
        self.add(_row("Data:", self.date_inp))
        self.add(_row("Descrição:", self.desc_inp))
        self.add(action_button("Transferir entre contas", lambda *_: self._transfer()))
        self.msg = message_label()
        self.add(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.add(self.list_box)
        self._reload()

    def on_show(self):
        self._reload()

    def _reload(self):
        accounts = self.app.services.finance.list_accounts()
        names = [a["name"] for a in accounts] or ["(nenhuma conta)"]
        self._by_name = {a["name"]: a["id"] for a in accounts}
        for spin in (self.from_spin, self.to_spin):
            spin.values = names
            if spin.text not in names:
                spin.text = names[0]
        if len(names) > 1 and self.to_spin.text == self.from_spin.text:
            self.to_spin.text = names[1]
        self.list_box.clear_widgets()
        total = 0
        for a in accounts:
            balance = self.app.services.finance.account_balance(a["id"])
            total += balance
            self.list_box.add_widget(
                wrap_label(
                    f"{a['name']} [{enum_label('account_kind', a['kind'])}] — saldo {format_brl(balance)}",
                    size=sp(14),
                )
            )
        self.list_box.add_widget(wrap_label(f"Total: {format_brl(total)}", bold=True, size=sp(14), color=CURRENT["primary_text"]))

    def _create(self):
        try:
            self.app.services.finance.create_account(
                self.name_inp.text.strip(),
                kind=normalize_choice("account_kind", self.kind_spin.text, default="bank"),
                opening_balance_cents=parse_money_cents(self.opening_inp.text or "0"),
            )
            self.msg.text = "Conta criada."
            self.name_inp.text = ""
            self.opening_inp.text = ""
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _transfer(self):
        try:
            src, dst = self._by_name.get(self.from_spin.text), self._by_name.get(self.to_spin.text)
            if not src or not dst:
                raise ValueError("selecione contas de origem e destino")
            self.app.services.finance.transfer(
                src,
                dst,
                parse_money_cents(self.amount_inp.text or "0"),
                occurred_date=self.date_inp.text.strip(),
                description=self.desc_inp.text.strip(),
            )
            self.msg.text = "Transferência registrada (não é receita/despesa)."
            self.amount_inp.text = ""
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
