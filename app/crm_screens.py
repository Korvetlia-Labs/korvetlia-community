# SPDX-License-Identifier: MIT
"""Telas de Atividades (CRM) e Contratos — seleção por nome, sem digitar UUID."""

from __future__ import annotations

from functools import partial

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout

from app.screens import BaseScreen
from app.theme import CURRENT
from app.ui import ButtonRow, FieldRow, action_button, message_label, selector, text_input, wrap_label
from core.domain.money import format_brl, parse_money_cents

SEM_CLIENTE = "(sem cliente)"


def _party_labels(parties):
    """Rótulos únicos por parte (nomes repetidos ganham sufixo do documento/id).

    Garante unicidade mesmo quando o sufixo colide com o nome de outra parte.
    """
    labels = {}
    seen = set()
    for p in parties:
        base = label = p["name"]
        suffix = p.get("document") or p["id"][:8]
        n = 0
        while label in seen:
            n += 1
            label = f"{base} ({suffix})" if n == 1 else f"{base} ({suffix}-{n})"
        seen.add(label)
        labels[label] = p["id"]
    return labels


def _party_spinner(app):
    spin = selector(text=SEM_CLIENTE, size_hint_y=None, height=dp(40))
    spin._by_label = _party_labels(app.services.crm.list_parties())
    labels = [SEM_CLIENTE, *spin._by_label]
    spin.values = labels
    spin.text = labels[1] if len(labels) > 1 else SEM_CLIENTE
    return spin


def _reload_party_spinner(spin, app):
    spin._by_label = _party_labels(app.services.crm.list_parties())
    labels = [SEM_CLIENTE, *spin._by_label]
    spin.values = labels
    if spin.text not in labels:
        spin.text = labels[1] if len(labels) > 1 else SEM_CLIENTE


def _row(label, widget):
    return FieldRow(label, widget, label_share=0.26)


class ActivitiesScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Atividades, tarefas e follow-ups", **kw)
        self.selected = None
        self.party_spin = _party_spinner(app)
        self.kind_spin = selector(
            text="follow_up",
            values=["call", "email", "meeting", "task", "note", "follow_up"],
            size_hint_y=None,
            height=dp(40),
        )
        self.title_inp = text_input("Título (ex.: ligar para retorno)")
        self.due_inp = text_input("Vencimento AAAA-MM-DD (opcional)")
        self.add(_row("Cliente:", self.party_spin))
        self.add(_row("Tipo:", self.kind_spin))
        self.add(_row("Título:", self.title_inp))
        self.add(_row("Vencimento:", self.due_inp))
        self.add(
            ButtonRow(
                action_button("Registrar atividade", lambda *_: self._create(), primary=True),
                action_button("Concluir selecionada", lambda *_: self._complete()),
                action_button("Atualizar", lambda *_: self._reload()),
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
        _reload_party_spinner(self.party_spin, self.app)
        self.list_box.clear_widgets()
        activities = self.app.services.crm.list_activities()
        if not activities:
            self.list_box.add_widget(wrap_label("Nenhuma atividade registrada.", size=sp(13), color=CURRENT["muted"]))
        for a in activities:
            mark = "✓ " if a["done"] else "• "
            due = f" — vence {a['due_date']}" if a.get("due_date") else ""
            text = f"{mark}[{a['kind']}] {a['title']} ({a.get('party_name') or 'sem cliente'}){due}"
            self.list_box.add_widget(action_button(text, partial(lambda *_x, aid=a["id"], t=text: self._select(aid, t))))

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
        self.title_inp = text_input("Título/objeto do contrato")
        self.value_inp = text_input("Valor total (R$)")
        self.start_inp = text_input("Início AAAA-MM-DD")
        self.end_inp = text_input("Término AAAA-MM-DD")
        self.add(_row("Cliente:", self.party_spin))
        self.add(_row("Título:", self.title_inp))
        self.add(_row("Valor:", self.value_inp))
        self.add(_row("Início:", self.start_inp))
        self.add(_row("Fim:", self.end_inp))
        self.add(
            ButtonRow(
                action_button("Criar contrato", lambda *_: self._create(), primary=True),
                action_button("Encerrar selecionado", lambda *_: self._status("ended")),
                action_button("Cancelar selecionado", lambda *_: self._status("cancelled")),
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
        _reload_party_spinner(self.party_spin, self.app)
        self.list_box.clear_widgets()
        contracts = self.app.services.contracts.list_contracts()
        if not contracts:
            self.list_box.add_widget(wrap_label("Nenhum contrato cadastrado.", size=sp(13), color=CURRENT["muted"]))
        for c in contracts:
            text = (
                f"{c['number']} — {c['title']} ({c.get('party_name') or 'sem cliente'}) — "
                f"{format_brl(c['amount_cents'])} — {c['status']}" + (f" — até {c['end_date']}" if c.get("end_date") else "")
            )
            self.list_box.add_widget(action_button(text, partial(lambda *_x, cid=c["id"], t=text: self._select(cid, t))))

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
