# SPDX-License-Identifier: MIT
"""Tela empresarial v0.8.0: atendimento, automações locais, agenda e orçamento."""

from __future__ import annotations

from functools import partial

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout

from app.crm_screens import _party_spinner, _reload_party_spinner, _row
from app.screens import BaseScreen
from app.theme import CURRENT
from app.ui import (
    ButtonRow,
    Card,
    SectionHeader,
    action_button,
    message_label,
    selector,
    text_input,
    wrap_label,
)
from core.domain.money import format_brl, parse_money_cents

PRIORITY_LABELS = {"low": "Baixa", "medium": "Média", "high": "Alta", "urgent": "Urgente"}
TRIGGER_LABELS = {
    "overdue_financial_entries": "Títulos vencidos",
    "upcoming_activities": "Atividades próximas",
    "expiring_contracts": "Contratos expirando",
    "low_stock": "Estoque baixo",
    "overdue_tickets": "Chamados atrasados",
}
ACTION_LABELS = {"notify": "Notificar", "create_activity": "Criar tarefa"}


class SupportAutomationScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Atendimento, automações e agenda", **kw)
        self.selected_ticket = None
        self.party_spin = _party_spinner(app)
        self.msg = message_label()
        self._build_tickets()
        self._build_automation()
        self._build_agenda_and_budget()
        self._reload_tickets()
        self._reload_rules()
        self._reload_notifications()

    @staticmethod
    def _box():
        box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        return box

    # -- chamados ---------------------------------------------------------------
    def _build_tickets(self):
        card = Card()
        card.add_widget(SectionHeader("Chamados / atendimento", "Registro local de tickets, interações, prazos e satisfação."))
        self.ticket_subject = text_input("Assunto do chamado")
        self.ticket_desc = text_input("Descrição inicial")
        self.ticket_priority = selector(text="Média", values=list(PRIORITY_LABELS.values()), size_hint_y=None, height=dp(40))
        self.ticket_due = text_input("Prazo AAAA-MM-DD (opcional)")
        card.add_widget(_row("Cliente:", self.party_spin))
        card.add_widget(_row("Assunto:", self.ticket_subject))
        card.add_widget(_row("Descrição:", self.ticket_desc))
        card.add_widget(_row("Prioridade:", self.ticket_priority))
        card.add_widget(_row("Prazo:", self.ticket_due))
        card.add_widget(ButtonRow(action_button("Abrir chamado", lambda *_: self._create_ticket(), primary=True)))
        self.interaction_inp = text_input("Mensagem para o chamado selecionado")
        card.add_widget(_row("Interação:", self.interaction_inp))
        card.add_widget(
            ButtonRow(
                action_button("Adicionar interação", lambda *_: self._interact()),
                action_button("Resolver", lambda *_: self._ticket_status("resolved")),
                action_button("Fechar", lambda *_: self._ticket_status("closed")),
                action_button("Atualizar", lambda *_: self._reload_tickets()),
            )
        )
        self.ticket_metrics_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.ticket_metrics_label)
        self.tickets_box = self._box()
        card.add_widget(self.tickets_box)
        self.add(card)

    def _reload_tickets(self):
        _reload_party_spinner(self.party_spin, self.app)
        self.tickets_box.clear_widgets()
        tickets = self.app.services.support.list_tickets()
        if not tickets:
            self.tickets_box.add_widget(wrap_label("Nenhum chamado registrado.", size=sp(13), color=CURRENT["muted"]))
        for t in tickets:
            text = (
                f"{t['number']} [{PRIORITY_LABELS.get(t['priority'], t['priority'])}] {t['subject']} — "
                f"{t['status']} ({t.get('party_name') or 'sem cliente'})"
            )
            self.tickets_box.add_widget(action_button(text, partial(lambda *_x, tid=t["id"], tx=text: self._select_ticket(tid, tx))))
        try:
            m = self.app.services.support.ticket_metrics()
            self.ticket_metrics_label.text = (
                f"Total: {m['total']} · vencidos: {m['overdue']} · "
                f"tempo médio: {m['avg_resolution_hours'] if m['avg_resolution_hours'] is not None else '—'} h · "
                f"satisfação: {m['avg_satisfaction'] if m['avg_satisfaction'] is not None else '—'}"
            )
        except Exception as exc:  # tela permanece utilizável
            self.ticket_metrics_label.text = f"Indicadores indisponíveis: {exc}"

    def _select_ticket(self, tid, text):
        self.selected_ticket = tid
        self.msg.text = f"Chamado selecionado: {text}"

    def _create_ticket(self):
        try:
            party_id = self.party_spin._by_label.get(self.party_spin.text)
            prio_key = {v: k for k, v in PRIORITY_LABELS.items()}.get(self.ticket_priority.text, "medium")
            self.app.services.support.create_ticket(
                self.ticket_subject.text.strip(),
                party_id=party_id,
                description=self.ticket_desc.text.strip(),
                priority=prio_key,
                due_date=self.ticket_due.text.strip(),
            )
            self.msg.text = "Chamado aberto."
            self.ticket_subject.text = ""
            self.ticket_desc.text = ""
            self._reload_tickets()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _interact(self):
        if not self.selected_ticket:
            self.msg.text = "Selecione um chamado primeiro."
            return
        try:
            self.app.services.support.add_interaction(self.selected_ticket, self.interaction_inp.text.strip())
            self.msg.text = "Interação adicionada."
            self.interaction_inp.text = ""
            self._reload_tickets()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _ticket_status(self, status):
        if not self.selected_ticket:
            self.msg.text = "Selecione um chamado primeiro."
            return
        try:
            self.app.services.support.change_status(self.selected_ticket, status)
            self.msg.text = f"Chamado marcado como {status}."
            self._reload_tickets()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    # -- automações e notificações ---------------------------------------------
    def _build_automation(self):
        card = Card()
        card.add_widget(SectionHeader("Automações locais e notificações", "Gatilhos e ações avaliados sob demanda, sem serviços externos."))
        self.rule_name = text_input("Nome da automação")
        self.rule_trigger = selector(
            text=next(iter(TRIGGER_LABELS.values())),
            values=list(TRIGGER_LABELS.values()),
            size_hint_y=None,
            height=dp(40),
        )
        self.rule_action = selector(text="Notificar", values=list(ACTION_LABELS.values()), size_hint_y=None, height=dp(40))
        self.rule_days = text_input("Dias (padrão: 7 atividades, 30 contratos, 1 financeiro)")
        card.add_widget(_row("Regra:", self.rule_name))
        card.add_widget(_row("Gatilho:", self.rule_trigger))
        card.add_widget(_row("Ação:", self.rule_action))
        card.add_widget(_row("Dias:", self.rule_days))
        card.add_widget(
            ButtonRow(
                action_button("Criar automação", lambda *_: self._create_rule(), primary=True),
                action_button("Executar agora", lambda *_: self._evaluate()),
                action_button("Marcar notificações como lidas", lambda *_: self._read_all()),
            )
        )
        self.rules_box = self._box()
        card.add_widget(self.rules_box)
        self.notifications_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.notifications_label)
        self.add(card)

    def _reload_rules(self):
        self.rules_box.clear_widgets()
        rules = self.app.services.automation.list_rules()
        if not rules:
            self.rules_box.add_widget(wrap_label("Nenhuma automação cadastrada.", size=sp(13), color=CURRENT["muted"]))
        for r in rules:
            text = (
                f"[{TRIGGER_LABELS.get(r['trigger_event'], r['trigger_event'])} → "
                f"{ACTION_LABELS.get(r['action_type'], r['action_type'])}] {r['name']}"
                + (f" · última execução: {r['last_run_at']}" if r.get("last_run_at") else "")
            )
            self.rules_box.add_widget(action_button(text, partial(lambda *_x, rid=r["id"], tx=text: self._select_rule(rid, tx))))
        self.selected_rule = getattr(self, "selected_rule", None)

    def _select_rule(self, rid, text):
        self.selected_rule = rid
        self.msg.text = f"Automação selecionada: {text}"

    def _create_rule(self):
        try:
            trigger_key = {v: k for k, v in TRIGGER_LABELS.items()}.get(self.rule_trigger.text, self.rule_trigger.text)
            action_key = {v: k for k, v in ACTION_LABELS.items()}.get(self.rule_action.text, self.rule_action.text)
            days = self.rule_days.text.strip()
            conditions = {}
            if days:
                days_int = int(days)
                if trigger_key == "overdue_financial_entries":
                    conditions["min_days_overdue"] = days_int
                else:
                    conditions["days_ahead"] = days_int
            self.app.services.automation.create_rule(self.rule_name.text.strip(), trigger_key, action_key, conditions=conditions)
            self.msg.text = "Automação criada."
            self.rule_name.text = ""
            self._reload_rules()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _evaluate(self):
        try:
            result = self.app.services.automation.evaluate_all()
            self.msg.text = (
                f"Avaliação concluída: {result['rules']} regra(s), {result['created']} registro(s), {result['failed']} falha(s)."
            )
            self._reload_rules()
            self._reload_notifications()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _reload_notifications(self):
        notes = self.app.services.automation.list_notifications(limit=10)
        unread = sum(1 for n in notes if not n.get("read_at"))
        if not notes:
            self.notifications_label.text = "Nenhuma notificação."
            return
        latest = " | ".join(f"{'●' if not n.get('read_at') else '○'} {n['title']}" for n in notes[:5])
        self.notifications_label.text = f"{unread} não lida(s) · {latest}"

    def _read_all(self):
        try:
            count = self.app.services.automation.mark_all_notifications_read()
            self.msg.text = f"{count} notificação(ões) marcada(s) como lida(s)."
            self._reload_notifications()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    # -- agenda e orçamento -----------------------------------------------------
    def _build_agenda_and_budget(self):
        card = Card()
        card.add_widget(
            SectionHeader("Agenda e orçamento gerencial", "Itens reais do período e comparativo planejado × realizado (gerencial).")
        )
        self.agenda_start = text_input("AAAA-MM-DD")
        self.agenda_end = text_input("AAAA-MM-DD")
        card.add_widget(_row("Agenda de:", self.agenda_start))
        card.add_widget(_row("Até:", self.agenda_end))
        card.add_widget(ButtonRow(action_button("Exibir agenda", lambda *_: self._load_agenda(), primary=True)))
        self.agenda_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.agenda_label)

        self.budget_period = text_input("YYYY-MM")
        self.budget_amount = text_input("Valor orçado (R$)")
        self.budget_notes = text_input("Observação (opcional)")
        card.add_widget(_row("Período:", self.budget_period))
        card.add_widget(_row("Orçado:", self.budget_amount))
        card.add_widget(_row("Notas:", self.budget_notes))
        card.add_widget(
            ButtonRow(
                action_button("Salvar orçamento", lambda *_: self._save_budget(), primary=True),
                action_button("Planejado × realizado", lambda *_: self._budget_report()),
            )
        )
        self.budget_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.budget_label)
        self.add(card)

    def _load_agenda(self):
        try:
            items = self.app.services.automation.agenda(self.agenda_start.text.strip(), self.agenda_end.text.strip())
            if not items:
                self.agenda_label.text = "Nenhum compromisso no período."
                return
            lines = [f"{i['date']} · {i['type']} · {i['title']} ({i['status']})" for i in items[:20]]
            more = f"\n… +{len(items) - 20} item(ns)" if len(items) > 20 else ""
            self.agenda_label.text = "\n".join(lines) + more
        except Exception as exc:
            self.agenda_label.text = f"Erro: {exc}"

    def _save_budget(self):
        try:
            cents = parse_money_cents(self.budget_amount.text)
            self.app.services.finance.set_budget(self.budget_period.text.strip(), cents, notes=self.budget_notes.text.strip())
            self.msg.text = f"Orçamento salvo: {format_brl(cents)} em {self.budget_period.text.strip()}."
            self._budget_report()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _budget_report(self):
        try:
            report = self.app.services.finance.budget_vs_actual(self.budget_period.text.strip())
            header = (
                f"{report['period']}: orçado {format_brl(report['total_budget_cents'])} · "
                f"realizado {format_brl(report['total_actual_cents'])} · "
                f"variação {format_brl(report['total_variance_cents'])} (gerencial)"
            )
            lines = [header]
            for item in report["items"]:
                lines.append(
                    f"• {item['cost_center_name']} / {item['category_name']}: "
                    f"orçado {format_brl(item['budget_cents'])}, realizado {format_brl(item['actual_cents'])}, "
                    f"variação {item['variance_pct']:.1f}%"
                )
            self.budget_label.text = "\n".join(lines)
        except Exception as exc:
            self.budget_label.text = f"Erro: {exc}"

    def on_show(self):
        self._reload_tickets()
        self._reload_rules()
        self._reload_notifications()
