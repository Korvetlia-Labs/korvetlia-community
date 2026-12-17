# SPDX-License-Identifier: MIT
"""Tela de Extrato: movimentos por conta com conciliação."""

from __future__ import annotations

from functools import partial

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout

from app.crm_screens import _row
from app.screens import BaseScreen
from app.theme import CURRENT
from app.ui import ButtonRow, action_button, message_label, selector, text_input, wrap_label
from core.domain.money import format_brl
from core.i18n import enum_label

SIGN = {
    "receipt": "+",
    "transfer_in": "+",
    "reversal_payment": "+",
    "payment": "−",
    "transfer_out": "−",
    "reversal_receipt": "−",
    "opening": "+",
}


class StatementScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Extrato e conciliação por conta", **kw)
        self.selected = None
        self.accounts = app.services.finance.list_accounts()
        names = [a["name"] for a in self.accounts] or ["(nenhuma conta)"]
        self.acc_spin = selector(text=names[0], values=names, size_hint_y=None, height=dp(40))
        self.filter_spin = selector(
            text="Não conciliados", values=["Não conciliados", "Todos"], size_hint_y=None, height=dp(40)
        )
        self.add(_row("Conta:", self.acc_spin))
        self.add(_row("Filtro:", self.filter_spin))
        self.add(
            ButtonRow(
                action_button("Atualizar", lambda *_: self._reload(), primary=True),
                action_button("Conciliar selecionado", lambda *_: self._reconcile(True)),
                action_button("Desconciliar", lambda *_: self._reconcile(False)),
                action_button("Estornar movimento", lambda *_: self._reverse()),
            )
        )
        self.ofx_inp = text_input("Caminho do extrato OFX…")
        self.add(self.ofx_inp)
        self.add(
            ButtonRow(
                action_button("Pré-visualizar OFX", lambda *_: self._preview_ofx()),
                action_button("Importar OFX para esta conta", lambda *_: self._import_ofx(), primary=True),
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

    def _account_id(self):
        for a in self.accounts:
            if a["name"] == self.acc_spin.text:
                return a["id"]
        return None

    def _reload(self):
        self.accounts = self.app.services.finance.list_accounts()
        names = [a["name"] for a in self.accounts]
        if names:
            self.acc_spin.values = names
            if self.acc_spin.text not in names:
                self.acc_spin.text = names[0]
        self.list_box.clear_widgets()
        acc = self._account_id()
        if not acc:
            self.list_box.add_widget(wrap_label("Nenhuma conta financeira cadastrada.", size=sp(13), color=CURRENT["muted"]))
            return
        if self.filter_spin.text == "Não conciliados":
            moves = self.app.services.finance.unreconciled_movements(acc)
        else:
            moves = self.app.services.finance.cash_movements(acc)
        balance = self.app.services.finance.account_balance(acc)
        self.list_box.add_widget(wrap_label(f"Saldo da conta: {format_brl(balance)} — {len(moves)} movimento(s)", size=sp(13)))
        if not moves:
            self.list_box.add_widget(wrap_label("Nenhum movimento para o filtro.", size=sp(13), color=CURRENT["muted"]))
        for m in moves:
            mark = "✓ conciliado" if m.get("reconciled") else "pendente"
            text = (
                f"{m.get('occurred_date') or '—'} {SIGN.get(m['kind'], '')}{format_brl(m['amount_cents'])} "
                f"[{enum_label('movement_kind', m['kind'])}] {m.get('description') or ''} ({mark})"
            )
            self.list_box.add_widget(action_button(text, partial(lambda *_x, mid=m["id"], t=text: self._select(mid, t))))

    def _select(self, mid, text):
        self.selected = mid
        self.msg.text = f"Selecionado: {text}"

    def _preview_ofx(self):
        try:
            rep = self.app.services.import_export.preview_ofx(self.ofx_inp.text.strip())
            self.msg.text = (
                f"OFX: {rep['total']} transação(ões) · créditos {format_brl(rep['credits_cents'])} · "
                f"débitos {format_brl(rep['debits_cents'])}"
            )
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _import_ofx(self):
        acc = self._account_id()
        if not acc:
            self.msg.text = "Nenhuma conta financeira cadastrada."
            return
        try:
            rep = self.app.services.import_export.apply_ofx(self.ofx_inp.text.strip(), acc)
            self.msg.text = f"OFX importado: {rep['inserted']} movimento(s); {rep['skipped_duplicates']} duplicado(s) ignorado(s)."
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _reconcile(self, flag):
        if not self.selected:
            self.msg.text = "Selecione um movimento primeiro."
            return
        try:
            self.app.services.finance.reconcile_movement(self.selected, reconciled=flag)
            self.msg.text = "Movimento conciliado." if flag else "Conciliação removida."
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _reverse(self):
        if not self.selected:
            self.msg.text = "Selecione um movimento primeiro."
            return
        try:
            self.app.services.finance.reverse_movement(self.selected, reason="Estorno pela tela")
            self.msg.text = "Movimento estornado (histórico preservado)."
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
