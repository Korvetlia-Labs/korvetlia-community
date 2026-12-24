# SPDX-License-Identifier: MIT
"""Telas de Projetos (com tarefas) e Inventário guiado."""

from __future__ import annotations

from functools import partial

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout

from app.crm_screens import _party_spinner, _reload_party_spinner, _row
from app.screens import BaseScreen
from app.theme import CURRENT
from app.ui import ButtonRow, action_button, message_label, selector, text_input, wrap_label
from core.domain.money import format_brl, format_qty, parse_money_cents, parse_qty_milli
from core.i18n import choices, enum_label, normalize_choice


class ProjectsScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Projetos e tarefas", **kw)
        self.selected_project = None
        self.selected_task = None
        self.party_spin = _party_spinner(app)
        self.name_inp = text_input("Nome do projeto")
        self.budget_inp = text_input("Orçamento (R$)")
        self.start_inp = text_input("Início AAAA-MM-DD")
        self.end_inp = text_input("Fim AAAA-MM-DD")
        self.add(_row("Cliente:", self.party_spin))
        self.add(_row("Projeto:", self.name_inp))
        self.add(_row("Orçamento:", self.budget_inp))
        self.add(_row("Início:", self.start_inp))
        self.add(_row("Fim:", self.end_inp))
        self.add(
            ButtonRow(
                action_button("Criar projeto", lambda *_: self._create_project(), primary=True),
                action_button("Atualizar", lambda *_: self._reload()),
            )
        )
        self.task_title = text_input("Título da tarefa do projeto selecionado")
        self.task_due = text_input("Vencimento da tarefa AAAA-MM-DD")
        self.task_priority = selector(text="Média", values=choices("task_priority"), size_hint_y=None, height=dp(40))
        self.task_parent = selector(text="(sem tarefa-mãe)", values=["(sem tarefa-mãe)"], size_hint_y=None, height=dp(40))
        self.add(_row("Tarefa:", self.task_title))
        self.add(_row("Vence:", self.task_due))
        self.add(_row("Prioridade:", self.task_priority))
        self.add(_row("Subtarefa de:", self.task_parent))
        self.add(
            ButtonRow(
                action_button("Adicionar tarefa", lambda *_: self._add_task(), primary=True),
                action_button("Concluir tarefa selecionada", lambda *_: self._complete_task(True)),
                action_button("Reabrir tarefa selecionada", lambda *_: self._complete_task(False)),
                action_button("Excluir tarefa selecionada", lambda *_: self._delete_task()),
            )
        )
        self.msg = message_label()
        self.add(self.msg)
        self.progress = wrap_label("", size=sp(13))
        self.add(self.progress)
        self.list_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.add(self.list_box)
        self._reload()

    def on_show(self):
        self._reload()

    def _reload(self):
        _reload_party_spinner(self.party_spin, self.app)
        self.list_box.clear_widgets()
        projects = self.app.services.projects.list_projects()
        if not projects:
            self.list_box.add_widget(wrap_label("Nenhum projeto cadastrado.", size=sp(13), color=CURRENT["muted"]))
        for p in projects:
            text = (
                f"{p['number']} — {p['name']} ({p.get('party_name') or 'sem cliente'}) — "
                f"{enum_label('project_status', p['status'])} — {format_brl(p['budget_cents'])}"
            )
            self.list_box.add_widget(action_button(text, partial(lambda *_x, pid=p["id"], t=text: self._select_project(pid, t))))
            if p["id"] == self.selected_project:
                tasks = self.app.services.projects.get_project(p["id"])["tasks"]
                self._parent_by_label = {"(sem tarefa-mãe)": None}
                for task in tasks:
                    label = f"{task['title']} ({task['id'][:8]})"
                    self._parent_by_label[label] = task["id"]
                parent_labels = list(self._parent_by_label)
                self.task_parent.values = parent_labels
                if self.task_parent.text not in parent_labels:
                    self.task_parent.text = "(sem tarefa-mãe)"
                for task in tasks:
                    done = "✓ " if task["done"] else "• "
                    due = f" — {task['due_date']}" if task.get("due_date") else ""
                    prio = f" [{enum_label('task_priority', task.get('priority') or 'medium')}]"
                    sub = " ↳" if task.get("parent_task_id") else ""
                    ttext = f"    {sub}{done}{task['title']}{prio}{due}"
                    self.list_box.add_widget(action_button(ttext, partial(lambda *_x, tid=task["id"]: self._select_task(tid))))

    def _select_project(self, pid, text):
        if self.selected_project != pid:
            self.selected_task = None
        self.selected_project = pid
        self.msg.text = f"Projeto: {text}" if text else "Projeto selecionado."
        prog = self.app.services.projects.progress(pid)
        self.progress.text = f"Progresso: {prog['done']}/{prog['total']} tarefas ({prog['pct']}%)"
        self._reload()

    def _select_task(self, tid):
        self.selected_task = tid
        self.msg.text = "Tarefa selecionada."

    def _create_project(self):
        try:
            party_id = self.party_spin._by_label.get(self.party_spin.text)
            pid = self.app.services.projects.create_project(
                self.name_inp.text.strip(),
                party_id=party_id,
                budget_cents=parse_money_cents(self.budget_inp.text or "0"),
                start_date=self.start_inp.text.strip(),
                end_date=self.end_inp.text.strip(),
            )
            self.selected_project = pid
            self.msg.text = "Projeto criado."
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _add_task(self):
        if not self.selected_project:
            self.msg.text = "Selecione ou crie um projeto primeiro."
            return
        try:
            priority = normalize_choice("task_priority", self.task_priority.text, default="medium")
            parent_id = getattr(self, "_parent_by_label", {}).get(self.task_parent.text)
            self.app.services.projects.add_task(
                self.selected_project,
                self.task_title.text.strip(),
                due_date=self.task_due.text.strip(),
                priority=priority,
                parent_task_id=parent_id,
            )
            self.msg.text = "Tarefa adicionada."
            self.task_title.text = ""
            self._select_project(self.selected_project, "")
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _complete_task(self, done: bool = True):
        if not self.selected_task:
            self.msg.text = "Selecione uma tarefa na lista primeiro."
            return
        try:
            self.app.services.projects.complete_task(self.selected_task, done=done)
            self.msg.text = "Tarefa concluída." if done else "Tarefa reaberta."
            self._select_project(self.selected_project, "")
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _delete_task(self):
        if not self.selected_task:
            self.msg.text = "Selecione uma tarefa na lista primeiro."
            return
        try:
            self.app.services.projects.delete_task(self.selected_task)
            self.selected_task = None
            self.msg.text = "Tarefa excluída (subtarefas em cascata)."
            self._select_project(self.selected_project, "")
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"


class InventoryScreen(BaseScreen):
    """Contagem guiada: uma linha por produto com estoque esperado e campo de contagem."""

    def __init__(self, app, **kw):
        super().__init__(app, "Inventário guiado (contagem física)", **kw)
        self.msg = wrap_label("Conte fisicamente, preencha as contagens e aplique. Linhas vazias são ignoradas.", size=sp(13))
        self.add(self.msg)
        self.low_label = wrap_label("", size=sp(13))
        self.add(self.low_label)
        self.add(
            ButtonRow(
                action_button("Recarregar produtos", lambda *_: self._reload()),
                action_button("Aplicar contagem", lambda *_: self._apply(), primary=True),
            )
        )
        self.box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.box.bind(minimum_height=self.box.setter("height"))
        self.add(self.box)
        self._reload()

    def on_show(self):
        self._reload()

    def _reload(self):
        self.box.clear_widgets()
        self.count_inputs = {}
        low = self.app.services.catalog.low_stock()
        if low:
            self.low_label.text = "Estoque baixo (≤ mínimo): " + "; ".join(
                f"{p['sku']} {p['name']} ({format_qty(p['stock_milli'])}/{format_qty(p['min_stock_milli'])})" for p in low
            )
        else:
            self.low_label.text = "Nenhum produto abaixo ou no estoque mínimo."
        for prod in self.app.services.catalog.list_products(kind="product"):
            inp = text_input("contagem")
            self.count_inputs[prod["id"]] = inp
            self.box.add_widget(wrap_label(f"{prod['sku']} — {prod['name']} (sistema: {format_qty(prod['stock_milli'])})", size=sp(13)))
            self.box.add_widget(inp)
        if not self.count_inputs:
            self.box.add_widget(wrap_label("Nenhum produto com estoque cadastrado.", size=sp(13), color=CURRENT["muted"]))

    def _apply(self):
        counts = {}
        for pid, inp in self.count_inputs.items():
            if inp.text.strip():
                try:
                    counts[pid] = parse_qty_milli(inp.text)
                except Exception as exc:
                    self.msg.text = f"Erro na contagem: {exc}"
                    return
        if not counts:
            self.msg.text = "Preencha ao menos uma contagem."
            return
        try:
            diffs = self.app.services.catalog.inventory_count(counts, reason="Inventário pela tela")
            changed = [d for d in diffs if d["diff_milli"] != 0]
            self.msg.text = f"Contagem aplicada: {len(changed)} ajuste(s). " + "; ".join(
                f"{d['sku']}: {format_qty(d['expected_milli'])}→{format_qty(d['counted_milli'])}" for d in changed[:5]
            )
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
