# SPDX-License-Identifier: MIT
"""Telas de Atividades (CRM) e Contratos — seleção por nome, sem digitar UUID."""

from __future__ import annotations

from functools import partial

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner

from app.screens import BaseScreen, _btn, _field_label, _input, _label
from app.theme import PRIMARY
from core.domain.money import format_brl, parse_money_cents

SEM_CLIENTE = "(sem cliente)"


def _row(label, widget):
    row = BoxLayout(spacing=6, size_hint_y=None, height=42)
    row.add_widget(_field_label(label, 0.25))
    row.add_widget(widget)
    return row


def _party_spinner(app):
    spin = Spinner(text=SEM_CLIENTE, size_hint_y=None, height=40)
    parties = app.services.crm.list_parties()
    spin._by_label = {p["name"]: p["id"] for p in parties}
    labels = [SEM_CLIENTE, *spin._by_label]
    spin.values = labels
    spin.text = labels[1] if len(labels) > 1 else SEM_CLIENTE
    return spin


def _reload_party_spinner(spin, app):
    parties = app.services.crm.list_parties()
    spin._by_label = {p["name"]: p["id"] for p in parties}
    labels = [SEM_CLIENTE, *spin._by_label]
    spin.values = labels
    if spin.text not in labels:
        spin.text = labels[1] if len(labels) > 1 else SEM_CLIENTE


class ActivitiesScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Atividades, tarefas e follow-ups", **kw)
        self.selected = None
        self.party_spin = _party_spinner(app)
        self.kind_spin = Spinner(
            text="follow_up",
            values=["call", "email", "meeting", "task", "note", "follow_up"],
            size_hint_y=None,
            height=40,
        )
        self.title_inp = _input("Título (ex.: ligar para retorno)")
        self.due_inp = _input("Vencimento AAAA-MM-DD (opcional)")
        self.add_widget(_row("Cliente:", self.party_spin))
        self.add_widget(_row("Tipo:", self.kind_spin))
        self.add_widget(_row("Título:", self.title_inp))
        self.add_widget(_row("Vencimento:", self.due_inp))
        btns = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns.add_widget(_btn("Registrar atividade", lambda *_: self._create(), primary=True))
        btns.add_widget(_btn("Concluir selecionada", lambda *_: self._complete()))
        btns.add_widget(_btn("Atualizar", lambda *_: self._reload()))
        self.add_widget(btns)
        self.msg = _label("", size=13, color=PRIMARY[:3] + (1,))
        self.add_widget(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=2, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(self.list_box)
        self.add_widget(scroll)
        self._reload()

    def _reload(self):
        _reload_party_spinner(self.party_spin, self.app)
        self.list_box.clear_widgets()
        for a in self.app.services.crm.list_activities():
            mark = "✓ " if a["done"] else "• "
            due = f" — vence {a['due_date']}" if a.get("due_date") else ""
            text = f"{mark}[{a['kind']}] {a['title']} ({a.get('party_name') or 'sem cliente'}){due}"
            self.list_box.add_widget(_btn(text[:170], partial(lambda *_x, aid=a["id"], t=text: self._select(aid, t))))

    def _select(self, aid, text):
        self.selected = aid
        self.msg.text = f"Selecionada: {text}"

    def _create(self):
        try:
            party_id = self.party_spin._by_label.get(self.party_spin.text)
            self.app.services.crm.log_activity(
                self.title_inp.text.strip(), party_id=party_id, kind=self.kind_spin.text, due_date=self.due_inp.text.strip()
            )
            self.msg.text = "Atividade registrada."
            self.title_inp.text = ""
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _complete(self):
        if not self.selected:
            self.msg.text = "Selecione uma atividade na lista primeiro."
            return
        try:
            self.app.services.crm.complete_activity(self.selected)
            self.msg.text = "Atividade concluída."
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"


class ContractsScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Contratos", **kw)
        self.selected = None
        self.party_spin = _party_spinner(app)
        self.title_inp = _input("Título/objeto do contrato")
        self.value_inp = _input("Valor total (R$)")
        self.start_inp = _input("Início AAAA-MM-DD")
        self.end_inp = _input("Término AAAA-MM-DD")
        self.add_widget(_row("Cliente:", self.party_spin))
        self.add_widget(_row("Título:", self.title_inp))
        self.add_widget(_row("Valor:", self.value_inp))
        self.add_widget(_row("Início:", self.start_inp))
        self.add_widget(_row("Fim:", self.end_inp))
        btns = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns.add_widget(_btn("Criar contrato", lambda *_: self._create(), primary=True))
        btns.add_widget(_btn("Encerrar selecionado", lambda *_: self._status("ended")))
        btns.add_widget(_btn("Cancelar selecionado", lambda *_: self._status("cancelled")))
        self.add_widget(btns)
        self.msg = _label("", size=13, color=PRIMARY[:3] + (1,))
        self.add_widget(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=2, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(self.list_box)
        self.add_widget(scroll)
        self._reload()

    def _reload(self):
        _reload_party_spinner(self.party_spin, self.app)
        self.list_box.clear_widgets()
        for c in self.app.services.contracts.list_contracts():
            text = (
                f"{c['number']} — {c['title']} ({c.get('party_name') or 'sem cliente'}) — "
                f"{format_brl(c['amount_cents'])} — {c['status']}" + (f" — até {c['end_date']}" if c.get("end_date") else "")
            )
            self.list_box.add_widget(_btn(text[:170], partial(lambda *_x, cid=c["id"], t=text: self._select(cid, t))))

    def _select(self, cid, text):
        self.selected = cid
        self.msg.text = f"Selecionado: {text}"

    def _create(self):
        try:
            party_id = self.party_spin._by_label.get(self.party_spin.text)
            cid = self.app.services.contracts.create_contract(
                self.title_inp.text.strip(),
                party_id=party_id,
                amount_cents=parse_money_cents(self.value_inp.text or "0"),
                start_date=self.start_inp.text.strip(),
                end_date=self.end_inp.text.strip(),
            )
            contract = self.app.services.contracts.get_contract(cid)
            self.msg.text = f"Contrato criado: {contract['number'] if contract else cid}"
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _status(self, status):
        if not self.selected:
            self.msg.text = "Selecione um contrato na lista primeiro."
            return
        try:
            self.app.services.contracts.update_status(self.selected, status)
            self.msg.text = f"Status atualizado: {status}"
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
