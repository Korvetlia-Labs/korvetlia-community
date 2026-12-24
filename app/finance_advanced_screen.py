# SPDX-License-Identifier: MIT
"""Tela Financeiro avançado: baixas com ajustes, rateios, DRE por centro, fluxo e fechamento."""

from __future__ import annotations

from datetime import date

from kivy.metrics import sp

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
from core.domain.money import format_brl, parse_money_cents


class FinanceAdvancedScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Financeiro avançado", **kw)
        self.selected_entry = None
        self._entry_by_label: dict[str, str] = {}
        self._account_by_label: dict[str, str] = {}
        self._cc_by_label: dict[str, str] = {}
        self.msg = message_label()
        self.add(self.msg)
        self._build_settle()
        self._build_allocations()
        self._build_reports()
        self._build_closing()
        self._reload_lists()

    def _build_settle(self):
        card = Card()
        card.add_widget(SectionHeader("Baixa com ajustes", "Caixa + desconto − juros − multa = principal aplicado."))
        self.entry_spin = selector(text="(carregando…)")
        self.account_spin = selector(text="(carregando…)")
        self.amount_inp = text_input("Valor em caixa (R$)")
        self.discount_inp = text_input("Desconto (R$)")
        self.interest_inp = text_input("Juros (R$)")
        self.fine_inp = text_input("Multa (R$)")
        self.date_inp = text_input("Data AAAA-MM-DD (opcional)")
        for label, widget in [
            ("Lançamento:", self.entry_spin),
            ("Conta:", self.account_spin),
            ("Caixa:", self.amount_inp),
            ("Desconto:", self.discount_inp),
            ("Juros:", self.interest_inp),
            ("Multa:", self.fine_inp),
            ("Data:", self.date_inp),
        ]:
            card.add_widget(FieldRow(label, widget, label_share=0.26))
        card.add_widget(ButtonRow(action_button("Registrar baixa", lambda *_: self._settle(), primary=True)))
        self.add(card)

    def _build_allocations(self):
        card = Card()
        card.add_widget(SectionHeader("Rateio por centro de custo", "A soma dos rateios deve igualar o valor do lançamento."))
        self.alloc_entry_spin = selector(text="(carregando…)")
        self.cc_spin = selector(text="(carregando…)")
        self.alloc_amount_inp = text_input("Valor do rateio (R$)")
        card.add_widget(FieldRow("Lançamento:", self.alloc_entry_spin, label_share=0.26))
        card.add_widget(FieldRow("Centro de custo:", self.cc_spin, label_share=0.26))
        card.add_widget(FieldRow("Valor:", self.alloc_amount_inp, label_share=0.26))
        card.add_widget(ButtonRow(action_button("Adicionar/atualizar rateio", lambda *_: self._allocate(), primary=True)))
        self.alloc_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.alloc_label)
        self.add(card)

    def _build_reports(self):
        card = Card()
        card.add_widget(SectionHeader("Relatórios gerenciais", "DRE por centro de custo e fluxo de caixa realizado/projetado."))
        today = date.today()
        self.start_inp = text_input("AAAA-MM-DD", text=today.replace(day=1).isoformat())
        self.end_inp = text_input("AAAA-MM-DD", text=today.isoformat())
        card.add_widget(FieldRow("Início:", self.start_inp, label_share=0.26))
        card.add_widget(FieldRow("Fim:", self.end_inp, label_share=0.26))
        card.add_widget(
            ButtonRow(
                action_button("DRE por centro", lambda *_: self._dre(), primary=True),
                action_button("Fluxo de caixa", lambda *_: self._cashflow()),
            )
        )
        self.report_label = wrap_label("", size=sp(13))
        card.add_widget(self.report_label)
        self.add(card)

    def _build_closing(self):
        card = Card()
        card.add_widget(SectionHeader("Fechamento de período", "Checklist de pendências, fechamento e reabertura auditada."))
        self.period_inp = text_input("Período AAAA-MM", text=date.today().strftime("%Y-%m"))
        card.add_widget(FieldRow("Período:", self.period_inp, label_share=0.26))
        card.add_widget(
            ButtonRow(
                action_button("Checklist", lambda *_: self._checklist()),
                action_button("Fechar período", lambda *_: self._close(True), primary=True),
                action_button("Reabrir período", lambda *_: self._close(False)),
            )
        )
        self.closing_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.closing_label)
        self.add(card)

    def on_show(self):
        self._reload_lists()

    def _reload_lists(self):
        finance = self.app.services.finance
        try:
            entries = finance.list_entries()
            accounts = finance.list_accounts()
            centers = finance.list_cost_centers()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
            return
        self._entry_by_label = {}
        for e in entries:
            if e["status"] in ("pending", "partial"):
                label = (
                    f"{e['number']} — {e['description'] or e['direction']} — "
                    f"{format_brl(e['amount_cents'] - e['paid_cents'])} em aberto ({e['status']})"
                )
                self._entry_by_label[label] = e["id"]
        labels = list(self._entry_by_label) or ["(nenhum lançamento em aberto)"]
        self.entry_spin.values = labels
        if self.entry_spin.text not in labels:
            self.entry_spin.text = labels[0]
        all_labels = {
            f"{e['number']} — {e['description'] or e['direction']} — {format_brl(e['amount_cents'])}": e["id"]
            for e in entries
            if e["status"] != "cancelled"
        }
        self._all_entry_by_label = all_labels
        a_labels = list(all_labels) or ["(nenhum lançamento)"]
        self.alloc_entry_spin.values = a_labels
        if self.alloc_entry_spin.text not in a_labels:
            self.alloc_entry_spin.text = a_labels[0]
        self._account_by_label = {a["name"]: a["id"] for a in accounts}
        acc_labels = list(self._account_by_label) or ["(nenhuma conta)"]
        self.account_spin.values = acc_labels
        if self.account_spin.text not in acc_labels:
            self.account_spin.text = acc_labels[0]
        self._cc_by_label = {c["name"]: c["id"] for c in centers}
        cc_labels = list(self._cc_by_label) or ["(nenhum centro de custo)"]
        self.cc_spin.values = cc_labels
        if self.cc_spin.text not in cc_labels:
            self.cc_spin.text = cc_labels[0]
        self._load_allocations()

    def _load_allocations(self):
        entry_id = getattr(self, "_all_entry_by_label", {}).get(self.alloc_entry_spin.text)
        if not entry_id:
            self.alloc_label.text = "Selecione um lançamento para ver os rateios."
            return
        try:
            allocs = self.app.services.finance.list_allocations(entry_id)
            self.alloc_label.text = (
                "Rateios: " + "; ".join(f"{a['cost_center_name']}={format_brl(a['amount_cents'])}" for a in allocs)
                if allocs
                else "Sem rateio (usa o centro de custo do lançamento)."
            )
        except Exception as exc:
            self.alloc_label.text = f"Rateios indisponíveis: {exc}"

    def _settle(self):
        try:
            entry_id = self._entry_by_label.get(self.entry_spin.text)
            account_id = self._account_by_label.get(self.account_spin.text)
            if not entry_id:
                raise ValueError("selecione um lançamento em aberto")
            if not account_id:
                raise ValueError("selecione uma conta")
            mid = self.app.services.finance.settle(
                entry_id,
                account_id,
                parse_money_cents(self.amount_inp.text),
                occurred_date=self.date_inp.text.strip(),
                discount_cents=parse_money_cents(self.discount_inp.text or "0"),
                interest_cents=parse_money_cents(self.interest_inp.text or "0"),
                fine_cents=parse_money_cents(self.fine_inp.text or "0"),
            )
            self.msg.text = f"Baixa registrada ({mid[:8]}…)."
            for inp in (self.amount_inp, self.discount_inp, self.interest_inp, self.fine_inp, self.date_inp):
                inp.text = ""
            self._reload_lists()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _allocate(self):
        try:
            entry_id = getattr(self, "_all_entry_by_label", {}).get(self.alloc_entry_spin.text)
            cc_id = self._cc_by_label.get(self.cc_spin.text)
            if not entry_id:
                raise ValueError("selecione um lançamento")
            if not cc_id:
                raise ValueError("selecione um centro de custo")
            amount = parse_money_cents(self.alloc_amount_inp.text)
            entry = self.app.services.finance.get_entry(entry_id)
            existing = {a["cost_center_id"]: a["amount_cents"] for a in self.app.services.finance.list_allocations(entry_id)}
            existing[cc_id] = amount
            allocations = [{"cost_center_id": k, "amount_cents": v} for k, v in existing.items()]
            self.app.services.finance.set_entry_allocations(entry_id, allocations)
            self.alloc_amount_inp.text = ""
            self.msg.text = f"Rateio salvo para {entry['number']}."
            self._load_allocations()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _dre(self):
        try:
            dre = self.app.services.finance.income_statement_by_cost_center(self.start_inp.text.strip(), self.end_inp.text.strip())
            lines = [
                f"{c['cost_center']}: receita {format_brl(c['revenue_cents'])} · "
                f"despesa {format_brl(c['expense_cents'])} · resultado {format_brl(c['result_cents'])}"
                for c in dre["centers"]
            ]
            total_line = (
                f"Total: receita {format_brl(dre['total_revenue_cents'])} · "
                f"despesa {format_brl(dre['total_expense_cents'])} · resultado {format_brl(dre['total_result_cents'])}"
            )
            self.report_label.text = (
                f"DRE gerencial por centro ({dre['start_date']} a {dre['end_date']}):\n"
                + ("\n".join(lines) or "Sem lançamentos no período.")
                + "\n"
                + total_line
            )
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _cashflow(self):
        try:
            rep = self.app.services.finance.cashflow_report(self.start_inp.text.strip(), self.end_inp.text.strip())
            lines = [
                f"{a['account_name']}: abertura {format_brl(a['opening_cents'])} · "
                f"recebido {format_brl(a['receipts_cents'])} · pago {format_brl(a['payments_cents'])} · "
                f"saldo {format_brl(a['closing_cents'])}"
                for a in rep["by_account"]
            ]
            total_line = (
                f"Total: abertura {format_brl(rep['opening_balance_cents'])} · "
                f"recebido {format_brl(rep['receipts_cents'])} · pago {format_brl(rep['payments_cents'])} · "
                f"líquido {format_brl(rep['net_cents'])} · fechamento {format_brl(rep['closing_balance_cents'])}"
            )
            self.report_label.text = (
                f"Fluxo realizado ({rep['start_date']} a {rep['end_date']}):\n"
                + "\n".join(lines)
                + "\n"
                + total_line
                + f"\nProjeção por vencimento: {len(rep['projection'])} data(s)."
            )
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _checklist(self):
        try:
            c = self.app.services.finance.closing_checklist(self.period_inp.text.strip())
            self.closing_label.text = (
                f"Período {c['period']} ({'fechado' if c['closed'] else 'aberto'}): "
                f"a receber pendente {c['pending_receivables_count']} ({format_brl(c['pending_receivables_cents'])}) · "
                f"a pagar pendente {c['pending_payables_count']} ({format_brl(c['pending_payables_cents'])})."
            )
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _close(self, close: bool):
        try:
            period = self.period_inp.text.strip()
            if close:
                self.app.services.finance.close_period(period)
                self.msg.text = "Período fechado."
            else:
                self.app.services.finance.reopen_period(period, reason="Reabertura pela tela")
                self.msg.text = "Período reaberto (auditado)."
            self._checklist()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
