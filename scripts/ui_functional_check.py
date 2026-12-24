# SPDX-License-Identifier: MIT
"""Teste funcional de interface (requer display X11/Wayland).

Exercita as seções do aplicativo com ações reais sobre um banco temporário:
cria/edita/arquiva registros, confirma venda e compra, baixa e concilia
financeiro, conclui atividade/tarefa, calcula todas as calculadoras, favorita e
exporta biblioteca, gera CSV/backup e verifica integridade. Nenhum dado real é
tocado (KORVETLIA_DB aponta para um diretório temporário).

Uso: python scripts/ui_functional_check.py
Sai com código 1 se qualquer verificação falhar. Não roda em CI headless.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="korvetlia-ui-"))
os.environ["KORVETLIA_DB"] = str(TMP / "ui.db")

from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.uix.button import Button  # noqa: E402
from kivy.uix.label import Label  # noqa: E402
from kivy.uix.popup import Popup  # noqa: E402
from kivy.uix.textinput import TextInput  # noqa: E402

Window.size = (1024, 700)

from app.main import KorvetliaApp  # noqa: E402

failures: list[str] = []


def check(cond, msg):
    if cond:
        print("  ok:", msg)
    else:
        failures.append(msg)
        print("  FALHOU:", msg)


def walk(w):
    yield w
    for c in w.children:
        yield from walk(c)


def find_button(root, prefix):
    for w in walk(root):
        if isinstance(w, Button) and isinstance(getattr(w, "text", None), str) and w.text.startswith(prefix):
            return w
    return None


def press(root, prefix):
    b = find_button(root, prefix)
    if b is None:
        raise AssertionError(f"botão não encontrado: {prefix}")
    b.dispatch("on_press")


class FuncApp(KorvetliaApp):
    def build(self):
        root = super().build()
        Clock.schedule_once(self._run, 0.6)
        return root

    def go(self, screen_id):
        self.root.shell.show(screen_id)
        return self.root.shell.screens[screen_id]

    def _run(self, *_a):
        try:
            self.step_crm()
            self.step_products()
            self.step_sales()
            self.step_finance()
            self.step_activities()
            self.step_support()
            self.step_contracts()
            self.step_projects()
            self.step_inventory()
            self.step_statement()
            self.step_purchases()
            self.step_opportunities()
            self.step_accounts()
            self.step_calculators()
            self.step_library()
            self.step_settings()
            self.step_export()
            self.step_theme_and_keys()
        except Exception as exc:
            import traceback

            traceback.print_exc()
            failures.append(f"exceção: {exc}")
        print(f"\nRESULTADO: {len(failures)} falha(s)")
        for f in failures:
            print(" -", f)
        self._exit_code = 1 if failures else 0
        self.stop()

    # ------------------------------------------------------------------
    def step_crm(self):
        print("\n[CRM]")
        s = self.go("crm")
        s.inputs["name"].text = "Cliente UI"
        s.inputs["kind"].text = "customer"
        s.inputs["email"].text = "ui@example.com"
        s._save()
        check(s.msg.text.startswith("Salvo"), "cria cliente pela tela")
        rows = self.services.crm.list_parties(search="Cliente UI")
        check(len(rows) == 1 and rows[0]["email"] == "ui@example.com", "cliente persistido")
        s._select({**rows[0], "_id": rows[0]["id"]})
        s.inputs["name"].text = "Cliente UI Editado"
        s._save()
        check(any(p["name"] == "Cliente UI Editado" for p in self.services.crm.list_parties()), "edita cliente")
        s._select({**rows[0], "_id": rows[0]["id"]})
        s._delete_selected()
        check(not any(p["name"] == "Cliente UI Editado" for p in self.services.crm.list_parties()), "arquiva cliente")

    def step_products(self):
        print("\n[Produtos]")
        s = self.go("products")
        s.inputs["sku"].text = "UI-1"
        s.inputs["name"].text = "Produto UI"
        s.inputs["kind"].text = "product"
        s.inputs["price"].text = "10,50"
        s.inputs["stock"].text = "3"
        s.inputs["min_stock"].text = "8"
        s._save()
        prod = self.services.catalog.get_by_sku("UI-1")
        check(
            prod and prod["price_cents"] == 1050 and prod["stock_milli"] == 3000 and prod["min_stock_milli"] == 8000,
            "cria produto com preço/estoque/mínimo",
        )
        check([p["sku"] for p in self.services.catalog.low_stock()] == ["UI-1"], "produto abaixo do mínimo listado")
        s._select({**prod, "_id": prod["id"], "price": "10,50", "cost": "0,00", "min_stock": "8"})
        s.inputs["price"].text = "12,00"
        s._save()
        updated = self.services.catalog.get_product(prod["id"])
        check(updated["price_cents"] == 1200 and updated["min_stock_milli"] == 8000, "edita preço preservando estoque mínimo")

    def step_sales(self):
        print("\n[Vendas]")
        s = self.go("sales")
        s._reload_lists()
        s.prod_spin.text = next(t for t in s._prod_by_label if t.startswith("UI-1"))
        s.qty_inp.text = "1"
        s._create()
        sale = self.services.sales.list_sales()[0]
        check(sale["status"] == "draft", "cria rascunho")
        s._select(sale["id"], sale["number"])
        s._confirm()
        check(self.services.sales.get_sale(sale["id"])["status"] == "confirmed", "confirma venda")
        check(self.services.catalog.get_by_sku("UI-1")["stock_milli"] == 2000, "baixa estoque")
        press(s, "Cancelar venda selecionada")
        check(self.services.sales.get_sale(sale["id"])["status"] == "cancelled", "cancela venda pela tela")
        check("cancelada" in s.msg.text, f"mensagem de cancelamento: {s.msg.text}")
        check(self.services.catalog.get_by_sku("UI-1")["stock_milli"] == 3000, "cancela e devolve estoque")

    def step_finance(self):
        print("\n[Financeiro]")
        s = self.go("finance")
        s.inputs["direction"].text = "receivable"
        s.inputs["description"].text = "Conta UI"
        s.inputs["amount"].text = "10,00"
        s.inputs["due_date"].text = "2026-12-30"
        s._save()
        entry = [e for e in self.services.finance.list_entries(search="Conta UI") if e["status"] == "pending"][0]
        check(entry["amount_cents"] == 1000, "cria lançamento")
        s._select({**entry, "_id": entry["id"]})
        s.inputs["amount"].text = "4,00"
        press(s, "Baixar valor")
        check(self.services.finance.get_entry(entry["id"])["paid_cents"] == 400, "baixa parcial")
        s._select({**self.services.finance.get_entry(entry["id"]), "_id": entry["id"]})
        press(s, "Cancelar lançamento")
        check(self.services.finance.get_entry(entry["id"])["status"] == "partial", "não cancela com baixa")

    def step_activities(self):
        print("\n[Atividades]")
        s = self.go("activities")
        s.title_inp.text = "Ligar para cliente UI"
        s._create()
        acts = self.services.crm.list_activities()
        act = next(a for a in acts if a["title"] == "Ligar para cliente UI")
        s._select(act["id"], act["title"])
        s._complete()
        check(next(a for a in self.services.crm.list_activities() if a["id"] == act["id"])["done"] == 1, "conclui atividade")

    def step_support(self):
        print("\n[Atendimento, automações e orçamento]")
        s = self.go("support")
        s.ticket_subject.text = "Chamado UI"
        s.ticket_desc.text = "Aberto pelo teste funcional"
        s.ticket_priority.text = "Alta"
        s.ticket_due.text = "2026-12-30"
        s._create_ticket()
        ticket = [t for t in self.services.support.list_tickets() if t["subject"] == "Chamado UI"][0]
        check(ticket["priority"] == "high", "abre chamado")
        s._select_ticket(ticket["id"], ticket["number"])
        before = len(self.services.support.get_ticket(ticket["id"])["interactions"])
        s.interaction_inp.text = "Interação UI"
        s._interact()
        after = len(self.services.support.get_ticket(ticket["id"])["interactions"])
        check(after == before + 1, "adiciona interação ao chamado")
        s._ticket_status("resolved")
        check(self.services.support.get_ticket(ticket["id"])["status"] == "resolved", "resolve chamado")

        s.rule_name.text = "Regra UI estoque baixo"
        s.rule_trigger.text = "Estoque baixo"
        s.rule_action.text = "Notificar"
        s.rule_days.text = ""
        s._create_rule()
        rule = [r for r in self.services.automation.list_rules() if r["name"] == "Regra UI estoque baixo"][0]
        check(rule["trigger_event"] == "low_stock", "cria automação")
        s._evaluate()
        runs = self.services.automation.list_runs(rule["id"])
        check(len(runs) == 1, "executa automação e registra histórico")
        s._read_all()

        s.budget_period.text = "2026-12"
        s.budget_amount.text = "100,00"
        s.budget_notes.text = "Orçamento UI"
        s._save_budget()
        budget = self.services.finance.list_budgets("2026-12")[0]
        check(budget["amount_cents"] == 10000, "salva orçamento gerencial")
        s._budget_report()
        check("orçado" in s.budget_label.text, "exibe planejado × realizado")

        self.services.crm.log_activity("Agenda UI", due_date="2026-12-30")
        s.agenda_start.text = "2026-12-30"
        s.agenda_end.text = "2026-12-30"
        s._load_agenda()
        check("Agenda UI" in s.agenda_label.text, "carrega agenda")

    def step_contracts(self):
        print("\n[Contratos]")
        s = self.go("contracts")
        s.title_inp.text = "Contrato UI"
        s.value_inp.text = "99,90"
        s.start_inp.text = "2026-01-01"
        s.end_inp.text = "2026-12-31"
        s._create()
        c = [c for c in self.services.contracts.list_contracts() if c["title"] == "Contrato UI"][0]
        check(c["amount_cents"] == 9990 and c["status"] == "active", "cria contrato")
        s._select(c["id"], c["number"])
        s._status("ended")
        check(self.services.contracts.get_contract(c["id"])["status"] == "ended", "encerra contrato")

    def step_projects(self):
        print("\n[Projetos]")
        s = self.go("projects")
        s.name_inp.text = "Projeto UI"
        s.budget_inp.text = "500,00"
        s._create_project()
        p = [p for p in self.services.projects.list_projects() if p["name"] == "Projeto UI"][0]
        check(p["budget_cents"] == 50000, "cria projeto")
        s.task_title.text = "Tarefa UI"
        s._add_task()
        task = self.services.projects.get_project(p["id"])["tasks"][0]
        s._select_task(task["id"])
        s._complete_task()
        check(self.services.projects.progress(p["id"])["done"] == 1, "conclui tarefa")

    def step_inventory(self):
        print("\n[Inventário]")
        s = self.go("inventory")
        s._reload()
        pid = self.services.catalog.get_by_sku("UI-1")["id"]
        s.count_inputs[pid].text = "7"
        s._apply()
        check(self.services.catalog.get_product(pid)["stock_milli"] == 7000, "aplica contagem física")
        dash = self.go("dashboard")
        check("estoque baixo: 1" in dash.info.text, "painel conta estoque baixo")
        check("UI-1" in s.low_label.text, "inventário lista produto em estoque baixo")

    def step_statement(self):
        print("\n[Extrato]")
        s = self.go("statement")
        s.filter_spin.text = "Todos"
        s._reload()
        mov = s.list_box.children[1] if len(s.list_box.children) > 1 else None
        if mov is not None:
            m = self.services.finance.cash_movements()[0]
            s._select(m["id"], "mov")
            s._reconcile(True)
            check(self.services.finance.cash_movements()[0]["reconciled"] == 1, "concilia movimento")
            s._reconcile(False)
            check(self.services.finance.cash_movements()[0]["reconciled"] == 0, "desconcilia movimento")
            # estorno pela tela preserva o histórico e zera a baixa do lançamento
            s._select(m["id"], "mov")
            press(s, "Estornar movimento")
            check("estornado" in s.msg.text, f"estorna movimento pela tela: {s.msg.text}")
            entry = next(e for e in self.services.finance.list_entries(search="Conta UI"))
            check(entry["paid_cents"] == 0 and entry["status"] == "pending", "estorno desfaz a baixa parcial")
            s._reload()
        ofx = TMP / "extrato.ofx"
        ofx.write_text(
            "<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST>"
            "<STMTTRN><TRNTYPE>CREDIT<DTPOSTED>20260110<TRNAMT>42.00<MEMO>Recebimento UI</STMTTRN>"
            "</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>",
            encoding="utf-8",
        )
        s.ofx_inp.text = str(ofx)
        s._preview_ofx()
        check("1 transação" in s.msg.text, f"prévia OFX: {s.msg.text}")
        s._import_ofx()
        check("1 movimento" in s.msg.text, f"importa OFX: {s.msg.text}")
        s._import_ofx()
        check("0 movimento" in s.msg.text and "1 duplicado" in s.msg.text, f"OFX idempotente: {s.msg.text}")

    def step_purchases(self):
        print("\n[Compras]")
        self.services.crm.create_party("Fornecedor UI", kind="supplier")
        s = self.go("purchases")
        s._reload()
        s.supplier_spin.text = next(x for x in s._party_by_label if "Fornecedor UI" in x)
        s.prod_spin.text = next(x for x in s._prod_by_label if x.startswith("UI-1"))
        s.qty_inp.text = "2"
        s.cost_inp.text = "5,00"
        before = self.services.catalog.get_by_sku("UI-1")["stock_milli"]
        s._create()
        pur = self.services.sales.list_purchases()[0]
        s._select(pur["id"], pur["number"])
        s._confirm()
        after = self.services.catalog.get_by_sku("UI-1")["stock_milli"]
        check(after == before + 2000, "compra confirmada dá entrada no estoque")
        check(any(e["purchase_id"] == pur["id"] for e in self.services.finance.list_entries()), "compra gera conta a pagar")
        press(s, "Cancelar compra selecionada")
        check(self.services.sales.get_purchase(pur["id"])["status"] == "cancelled", "cancela compra pela tela")
        check(self.services.catalog.get_by_sku("UI-1")["stock_milli"] == before, "cancelar compra estorna o estoque")
        payoff = next(e for e in self.services.finance.list_entries() if e.get("purchase_id") == pur["id"])
        check(payoff["status"] == "cancelled", "cancelar compra cancela o pagável")

    def step_opportunities(self):
        print("\n[Oportunidades]")
        s = self.go("opportunities")
        s.title_inp.text = "Oportunidade UI"
        s.value_inp.text = "1.500,00"
        s.stage_spin.text = "Qualificação"
        s._create()
        opp = [o for o in self.services.crm.list_opportunities() if o["title"] == "Oportunidade UI"][0]
        check(opp["value_cents"] == 150000, "cria oportunidade com valor")
        s._select(opp["id"], opp["title"])
        s.move_spin.text = "Proposta"
        s._move()
        check(self.services.crm.list_opportunities(stage="proposal"), "move etapa")

    def step_accounts(self):
        print("\n[Contas]")
        s = self.go("accounts")
        s.name_inp.text = "Conta UI"
        s.opening_inp.text = "100,00"
        s._create()
        acc = [a for a in self.services.finance.list_accounts() if a["name"] == "Conta UI"][0]
        check(self.services.finance.account_balance(acc["id"]) == 10000, "cria conta com saldo inicial")
        others = [a for a in self.services.finance.list_accounts() if a["id"] != acc["id"]]
        source_before = self.services.finance.account_balance(others[0]["id"])
        s._reload()
        s.from_spin.text = others[0]["name"]
        s.to_spin.text = "Conta UI"
        s.amount_inp.text = "25,00"
        s._transfer()
        check(self.services.finance.account_balance(acc["id"]) == 12500, "transferência credita destino")
        check(self.services.finance.account_balance(others[0]["id"]) == source_before - 2500, "transferência debita origem")
        moves = [m for m in self.services.finance.cash_movements(acc["id"]) if m["kind"] == "transfer_in"]
        check(len(moves) == 1 and moves[0]["amount_cents"] == 2500, "movimento transfer_in")

    def step_calculators(self):
        print("\n[Calculadoras]")
        s = self.go("calculators")
        cases = {
            "Margem sobre preço": ("100", "60", ""),
            "Markup sobre custo": ("100", "60", ""),
            "Preço por markup": ("60", "66,67", ""),
            "Preço por margem": ("60", "40", ""),
            "Desconto": ("200", "15", ""),
            "Acréscimo": ("200", "15", ""),
            "Comissão": ("10.000,00", "3", ""),
            "Juros simples": ("1.000,00", "2", "12"),
            "Juros compostos": ("1.000,00", "2", "12"),
            "Ponto de equilíbrio": ("100", "60", "5.000"),
            "Parcela de financiamento (Price)": ("12.000,00", "2", "12"),
        }
        for kind in s.KINDS:
            s.kind.text = kind
            s.a.text, s.b.text, s.c.text = cases[kind]
            s._calc()
            check(not s.out.text.startswith("Erro") and s.out.text, f"calcula: {kind}")

    def step_library(self):
        print("\n[Biblioteca]")
        from app.markdown_view import MarkdownBody

        path = TMP / "exports"
        self.default_export_dir = path

        def clean_popups():
            for pop in [w for w in Window.children if isinstance(w, Popup)]:
                pop.dismiss(animation=False)

        def last_popup():
            return next(w for w in Window.children if isinstance(w, Popup))

        for kind in ("templates", "kits"):
            expected = 21 if kind == "templates" else 12
            s = self.go(kind)
            s.search_inp.text = ""
            s.cat.text = "Todas"
            s.refresh()
            items = self.services.library.list_items(kind)
            check(len(items) == expected, f"{kind}: {len(items)} itens listados")
            check(
                len([w for w in s.official_box.children if isinstance(w, Button)]) == len(items),
                f"{kind}: todos aparecem na tela",
            )
            # busca por conteúdo pela interface
            term = "Não confunda competência com caixa" if kind == "templates" else "Rotina do MEI"
            s.search_inp.text = term
            s.refresh()
            shown = [w for w in s.official_box.children if isinstance(w, Button)]
            check(len(shown) == 1, f"{kind}: busca por conteúdo filtra na tela")
            s.search_inp.text = ""
            s.cat.text = "Todas"
            s.refresh()
            s.dest_inp.text = str(path)

            item = items[0]
            # pré-visualização renderizada (sem markdown cru) e ações reais do popup
            s._open_official(item)
            popup = last_popup()
            check(any(isinstance(w, MarkdownBody) for w in walk(popup)), f"{kind}: pré-visualização renderizada")
            check(
                not any(isinstance(w, Label) and "| ---" in str(getattr(w, "text", "")) for w in walk(popup)),
                f"{kind}: sem markdown cru na prévia",
            )
            before = len(self.services.library.favorite_ids(kind))
            press(popup, "Favoritar")
            check(len(self.services.library.favorite_ids(kind)) == before + 1, f"{kind}: favorita pelo popup")
            clean_popups()

            s._open_official(item)
            press(last_popup(), "Exportar .md")
            check(any(path.iterdir()), f"{kind}: exporta .md oficial")
            clean_popups()

            s._open_official(item)
            press(last_popup(), "Usar")
            users = self.services.library.list_user_templates(source_kind=kind)
            check(len(users) == 1, f"{kind}: cria cópia editável pelo popup")
            clean_popups()

            # o filtro de categoria vale para o catálogo oficial e para "Meus"
            other = next(c for c in s.cat.values if c not in ("Todas", item["category"]))
            s.cat.text = other
            s.refresh()
            check(not [w for w in s.user_box.children if isinstance(w, Button)], f"{kind}: filtro de categoria em Meus funciona")
            s.cat.text = item["category"]
            s.refresh()
            check(bool([w for w in s.user_box.children if isinstance(w, Button)]), f"{kind}: cópia aparece na categoria certa")
            s.cat.text = "Todas"
            s.refresh()

            # editar pela UI (popup real) e salvar
            user_btn = next(w for w in s.user_box.children if isinstance(w, Button))
            user_btn.dispatch("on_press")
            popup = last_popup()
            inputs = [w for w in walk(popup) if isinstance(w, TextInput)]
            next(w for w in inputs if not w.multiline).text = "Editado na UI"
            next(w for w in inputs if w.multiline).text = "# Editado na UI\n"
            press(popup, "Salvar")
            edited = self.services.library.list_user_templates(source_kind=kind)[0]
            check(edited["name"] == "Editado na UI" and "Editado" in edited["content"], f"{kind}: edita e salva pela UI")
            check(s.msg.text.endswith("salvo."), f"{kind}: mensagem de salvo ({s.msg.text})")
            clean_popups()

            # exportar cópia pela UI
            user_btn = next(w for w in s.user_box.children if isinstance(w, Button))
            user_btn.dispatch("on_press")
            press(last_popup(), "Exportar .md")
            check(any(path.glob("editado-na-ui.md")), f"{kind}: exporta cópia")
            clean_popups()

            # duplicar cópia pela UI
            user_btn = next(w for w in s.user_box.children if isinstance(w, Button))
            user_btn.dispatch("on_press")
            press(last_popup(), "Duplicar")
            check(len(self.services.library.list_user_templates(source_kind=kind)) == 2, f"{kind}: duplica pela UI")
            clean_popups()

            # excluir todas as cópias pela UI
            while self.services.library.list_user_templates(source_kind=kind):
                user_btn = next(w for w in s.user_box.children if isinstance(w, Button))
                user_btn.dispatch("on_press")
                press(last_popup(), "Excluir")
                clean_popups()
            check(not self.services.library.list_user_templates(source_kind=kind), f"{kind}: exclui pela UI")

        # lote: todos os oficiais + cópia do usuário, conteúdo íntegro, sem sobrescrever
        s = self.go("templates")
        s.dest_inp.text = str(path / "lote")
        self.services.library.use_item("templates", "tpl-fluxo-caixa", name="Cópia do lote")
        s._export_all()
        lote = path / "lote"
        files = sorted(lote.glob("*.md"))
        check(len(files) == 21 + 12 + 1, f"lote: {len(files)} arquivos .md")
        check("Exportados 34 arquivos" in s.msg.text, f"lote: mensagem ({s.msg.text})")
        dre = lote / "tpl-dre-simplificado.md"
        oficial = self.services.library.get_content("templates", "tpl-dre-simplificado")
        check(dre.read_text(encoding="utf-8") == oficial, "lote: conteúdo íntegro")
        s._export_all()
        check(len(list(lote.glob("*.md"))) == 68, "lote repetido não sobrescreve (sufixos)")

    def step_export(self):
        print("\n[Exportar dados]")
        s = self.go("export")
        s.dataset_spin.text = next(v for v in s.dataset_spin.values if "(parties)" in v)
        s.format_spin.text = "todos"
        s.dest_inp.text = str(TMP / "export-todos")
        s._preview()
        popup = next(w for w in Window.children if isinstance(w, Popup))
        popup.dismiss()
        s._export()
        files = sorted(f.suffix for f in (TMP / "export-todos").iterdir())
        check(files == [".csv", ".json", ".md", ".ods", ".pdf", ".xlsx"], f"exporta 6 formatos: {files}")

    def step_settings(self):
        print("\n[Configurações]")
        s = self.go("settings")
        s.path_inp.text = str(TMP / "settings")
        s._export("parties")
        check((TMP / "settings").exists(), "exporta CSV")
        s._backup()
        backups = sorted((TMP / "settings").glob("backup-*.zip"))
        check(bool(backups), "cria backup ZIP")
        s._check()
        check("ok" in s.msg.text or "integrity" in s.msg.text, f"integridade: {s.msg.text}")
        # importação de CSV pela tela
        csv_path = TMP / "import.csv"
        csv_path.write_text("name,kind\nCliente Importado,customer\n", encoding="utf-8")
        s.import_entity.text = "parties"
        s.import_path.text = str(csv_path)
        s._preview_import()
        check("1 válida" in s.msg.text, f"prévia da importação: {s.msg.text}")
        s._apply_import()
        check(any(p["name"] == "Cliente Importado" for p in self.services.crm.list_parties()), "importa CSV pela tela")
        # restauração do backup criado ANTES da importação
        s._restore(str(backups[-1]))
        check("restaurado" in s.msg.text, f"restaura backup: {s.msg.text}")
        check(not any(p["name"] == "Cliente Importado" for p in self.services.crm.list_parties()), "restauração desfaz a importação")

    def step_theme_and_keys(self):
        print("\n[Tema e teclado]")
        from kivy.uix.label import Label

        from app.theme import CURRENT

        self.apply_theme("dark")
        check(CURRENT["bg"][0] < 0.2 and self.root.shell is not None, "aplica tema escuro")
        dash = self.go("dashboard")
        dash.refresh()
        check(dash.info.text, "painel funciona no tema escuro")
        self.apply_theme("light")
        check(CURRENT["bg"][0] > 0.9, "volta ao tema claro")

        def settle(frames=12):
            for _ in range(frames):
                Clock.tick()

        # Esc fecha popup (desktop)
        popup = Popup(title="teste", content=Label(text="x"))
        popup.open()
        Window.dispatch("on_key_down", 27, 0, "", [])
        settle()
        check(not [w for w in Window.children if isinstance(w, Popup)], "Esc fecha popup")

        # botão voltar do Android: tela -> painel -> sair
        import app.main as mainmod

        real_is_desktop = mainmod.is_desktop
        mainmod.is_desktop = lambda: False
        stopped = []
        real_stop = self.stop
        self.stop = lambda *a, **k: stopped.append(True)
        try:
            self.go("settings")
            Window.dispatch("on_key_down", 27, 0, "", [])
            settle()
            check(self.current_screen_id == "dashboard", "voltar no Android retorna ao painel")
            Window.dispatch("on_key_down", 27, 0, "", [])
            check(stopped == [True], "voltar no painel encerra o app")
        finally:
            self.stop = real_stop
            mainmod.is_desktop = real_is_desktop


if __name__ == "__main__":
    app = FuncApp()
    app.run()
    shutil.rmtree(TMP, ignore_errors=True)
    raise SystemExit(getattr(app, "_exit_code", 1))
