# SPDX-License-Identifier: MIT
"""Tela de Extrato: movimentos por conta com conciliação."""

from __future__ import annotations

from functools import partial

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner

from app.crm_screens import _row
from app.screens import BaseScreen, _btn, _label
from app.theme import PRIMARY
from core.domain.money import format_brl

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
        self.acc_spin = Spinner(text=names[0], values=names, size_hint_y=None, height=40)
        self.filter_spin = Spinner(text="Não conciliados", values=["Não conciliados", "Todos"], size_hint_y=None, height=40)
        self.add_widget(_row("Conta:", self.acc_spin))
        self.add_widget(_row("Filtro:", self.filter_spin))
        btns = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns.add_widget(_btn("Atualizar", lambda *_: self._reload(), primary=True))
        btns.add_widget(_btn("Conciliar selecionado", lambda *_: self._reconcile(True)))
        btns.add_widget(_btn("Desconciliar", lambda *_: self._reconcile(False)))
        self.add_widget(btns)
        self.msg = _label("", size=13, color=PRIMARY[:3] + (1,))
        self.add_widget(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=2, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(self.list_box)
        self.add_widget(scroll)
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
            self.list_box.add_widget(_label("Nenhuma conta financeira cadastrada."))
            return
        if self.filter_spin.text == "Não conciliados":
            moves = self.app.services.finance.unreconciled_movements(acc)
        else:
            moves = self.app.services.finance.cash_movements(acc)
        balance = self.app.services.finance.account_balance(acc)
        self.list_box.add_widget(_label(f"Saldo da conta: {format_brl(balance)} — {len(moves)} movimento(s)", size=13))
        for m in moves:
            mark = "✓ conciliado" if m.get("reconciled") else "pendente"
            text = (
                f"{m.get('occurred_date') or '—'} {SIGN.get(m['kind'], '')}{format_brl(m['amount_cents'])} "
                f"[{m['kind']}] {m.get('description') or ''} ({mark})"
            )
            self.list_box.add_widget(_btn(text[:175], partial(lambda *_x, mid=m["id"], t=text: self._select(mid, t))))

    def _select(self, mid, text):
        self.selected = mid
        self.msg.text = f"Selecionado: {text}"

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
