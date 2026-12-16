# SPDX-License-Identifier: MIT
"""Telas de Projetos (com tarefas) e Inventário guiado."""

from __future__ import annotations

from functools import partial

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView

from app.crm_screens import _party_spinner, _reload_party_spinner, _row
from app.screens import BaseScreen, _btn, _input, _label
from app.theme import PRIMARY
from core.domain.money import format_brl, format_qty, parse_money_cents, parse_qty_milli


class ProjectsScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Projetos e tarefas", **kw)
        self.selected_project = None
        self.selected_task = None
        self.party_spin = _party_spinner(app)
        self.name_inp = _input("Nome do projeto")
        self.budget_inp = _input("Orçamento (R$)")
        self.start_inp = _input("Início AAAA-MM-DD")
        self.end_inp = _input("Fim AAAA-MM-DD")
        self.add_widget(_row("Cliente:", self.party_spin))
        self.add_widget(_row("Projeto:", self.name_inp))
        self.add_widget(_row("Orçamento:", self.budget_inp))
        self.add_widget(_row("Início:", self.start_inp))
        self.add_widget(_row("Fim:", self.end_inp))
        btns = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns.add_widget(_btn("Criar projeto", lambda *_: self._create_project(), primary=True))
        btns.add_widget(_btn("Atualizar", lambda *_: self._reload()))
        self.add_widget(btns)
        self.task_title = _input("Título da tarefa do projeto selecionado")
        self.task_due = _input("Vencimento da tarefa AAAA-MM-DD")
        self.add_widget(_row("Tarefa:", self.task_title))
        self.add_widget(_row("Vence:", self.task_due))
        btns2 = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns2.add_widget(_btn("Adicionar tarefa", lambda *_: self._add_task(), primary=True))
        btns2.add_widget(_btn("Concluir tarefa selecionada", lambda *_: self._complete_task()))
        self.add_widget(btns2)
        self.msg = _label("", size=13, color=PRIMARY[:3] + (1,))
        self.add_widget(self.msg)
        self.progress = _label("", size=13)
        self.add_widget(self.progress)
        self.list_box = BoxLayout(orientation="vertical", spacing=2, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(self.list_box)
        self.add_widget(scroll)
        self._reload()

    def _reload(self):
        _reload_party_spinner(self.party_spin, self.app)
        self.list_box.clear_widgets()
        for p in self.app.services.projects.list_projects():
            text = f"{p['number']} — {p['name']} ({p.get('party_name') or 'sem cliente'}) — {p['status']} — {format_brl(p['budget_cents'])}"
            self.list_box.add_widget(_btn(text[:170], partial(lambda *_x, pid=p["id"], t=text: self._select_project(pid, t))))
            if p["id"] == self.selected_project:
                for task in self.app.services.projects.get_project(p["id"])["tasks"]:
                    done = "✓ " if task["done"] else "• "
                    due = f" — {task['due_date']}" if task.get("due_date") else ""
                    ttext = f"    {done}{task['title']}{due}"
                    self.list_box.add_widget(_btn(ttext[:170], partial(lambda *_x, tid=task["id"]: self._select_task(tid))))

    def _select_project(self, pid, text):
        self.selected_project = pid
        self.msg.text = f"Projeto: {text}"
        prog = self.app.services.projects.progress(pid)
        self.progress.text = f"Progresso: {prog['done']}/{prog['total']} tarefas ({prog['pct']}%)"
        self._reload()

    def _select_task(self, tid):
        self.selected_task = tid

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
            self.msg.text = "Selecione/ crie um projeto primeiro."
            return
        try:
            self.app.services.projects.add_task(self.selected_project, self.task_title.text.strip(), due_date=self.task_due.text.strip())
            self._select_project(self.selected_project, "")
            self.msg.text = "Tarefa adicionada."
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _complete_task(self):
        if not self.selected_task:
            self.msg.text = "Selecione uma tarefa na lista primeiro."
            return
        try:
            self.app.services.projects.complete_task(self.selected_task)
            self._select_project(self.selected_project, "")
            self.msg.text = "Tarefa concluída."
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"


class InventoryScreen(BaseScreen):
    """Contagem guiada: uma linha por produto com estoque esperado e campo de contagem."""

    def __init__(self, app, **kw):
        super().__init__(app, "Inventário guiado (contagem física)", **kw)
        self.msg = _label("Conte fisicamente, preencha as contagens e aplique. Linhas vazias são ignoradas.", size=13)
        self.add_widget(self.msg)
        btns = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns.add_widget(_btn("Recarregar produtos", lambda *_: self._reload()))
        btns.add_widget(_btn("Aplicar contagem", lambda *_: self._apply(), primary=True))
        self.add_widget(btns)
        self.box = BoxLayout(orientation="vertical", spacing=4, size_hint_y=None)
        self.box.bind(minimum_height=self.box.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(self.box)
        self.add_widget(scroll)
        self._reload()

    def _reload(self):
        self.box.clear_widgets()
        self.count_inputs = {}
        for prod in self.app.services.catalog.list_products(kind="product"):
            row = BoxLayout(spacing=6, size_hint_y=None, height=42)
            row.add_widget(_label(f"{prod['sku']} — {prod['name']} (sistema: {format_qty(prod['stock_milli'])})", size=13))
            inp = _input("contagem")
            row.add_widget(inp)
            self.count_inputs[prod["id"]] = inp
            self.box.add_widget(row)
        if not self.count_inputs:
            self.box.add_widget(_label("Nenhum produto com estoque cadastrado."))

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
