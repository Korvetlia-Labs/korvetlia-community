# SPDX-License-Identifier: MIT
"""Telas Kivy do Korvetlia Community — toda regra fica nos serviços (core/).

Nenhuma tela contém cálculo financeiro: apenas coleta entradas/saída e chama
serviços testados. Botão sem ação não é criado.

Responsividade: cada tela tem uma única área de rolagem vertical; formulários,
listas e mensagens crescem com o conteúdo e se adaptam da janela mínima ao
modo tela cheia. Nada de altura fixa que corte texto.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path

from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup
from kivy.uix.widget import Widget

from app.markdown_view import MarkdownBody
from app.theme import CURRENT, PRIMARY
from app.ui import (
    BodyScroll,
    BrandLogo,
    ButtonRow,
    Card,
    Divider,
    FieldRow,
    KpiCard,
    SectionHeader,
    action_button,
    message_label,
    section,
    selector,
    text_input,
    wrap_label,
)
from core.calculations import (
    apply_discount,
    apply_surcharge,
    break_even_units,
    commission_amount,
    compound_interest,
    financing_payment,
    margin_pct,
    markup_pct,
    price_from_margin,
    price_from_markup,
    simple_interest,
)
from core.domain.money import format_brl, format_qty, parse_decimal, parse_money_cents, parse_qty_milli
from core.i18n import choices, enum_label, normalize_choice


class BaseScreen(BoxLayout):
    """Tela com cabeçalho consistente (título + divisória) e uma única área de rolagem responsiva."""

    def __init__(self, app, title, **kw):
        super().__init__(orientation="vertical", padding=dp(12), spacing=dp(8), **kw)
        self.app = app
        self.screen_title = title
        header = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        header.add_widget(wrap_label(title, bold=True, size=sp(19), color=CURRENT["primary_text"]))
        header.add_widget(Divider())
        header.bind(minimum_height=header.setter("height"))
        self.header = header
        self.add_widget(header)
        self.scroll = BodyScroll()
        self.body = self.scroll.body
        self.add_widget(self.scroll)

    def add(self, widget):
        self.body.add_widget(widget)
        return widget

    def on_show(self):
        """Chamado pelo shell sempre que a tela é exibida (subclasses sobrescrevem)."""


class CashflowChart(Widget):
    """Barras mensais de líquido de caixa (recebido − pago), dados reais do dashboard."""

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(150))
        super().__init__(**kw)
        self.data: list[dict] = []
        self.bind(pos=self._draw, size=self._draw)

    def set_data(self, data):
        self.data = data
        self._draw()

    def _draw(self, *_a):
        self.canvas.clear()
        if not self.data or self.width <= 10 or self.height <= 10:
            return
        values = [d["net_cents"] for d in self.data]
        peak = max([abs(v) for v in values] + [1])
        slot = self.width / len(self.data)
        bar_w = max(slot * 0.55, 4)
        mid = self.y + self.height / 2
        with self.canvas:
            Color(*CURRENT["line"])
            Line(points=[self.x, mid, self.x + self.width, mid], width=1)
            for i, d in enumerate(self.data):
                v = d["net_cents"]
                h = (self.height / 2 - 14) * abs(v) / peak
                bx = self.x + slot * i + (slot - bar_w) / 2
                if v >= 0:
                    Color(*CURRENT["primary_text"])
                else:
                    Color(*CURRENT["danger_fg"])
                Rectangle(pos=(bx, mid if v >= 0 else mid - h), size=(bar_w, max(h, 1)))


class DashboardScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Painel geral", **kw)
        self.add(SectionHeader("Visão executiva", "Indicadores calculados sobre os dados locais deste banco."))
        self.kpis = {
            "balance": KpiCard("Saldo em contas"),
            "receivables": KpiCard("A receber"),
            "payables": KpiCard("A pagar"),
            "received": KpiCard("Recebido no mês"),
            "paid": KpiCard("Pago no mês"),
        }
        self.add(ButtonRow(*self.kpis.values()))
        self.info = wrap_label("", size=sp(14))
        self.add(self.info)
        self.add(SectionHeader("Fluxo de caixa", "Fluxo líquido mensal (recebido − pago), últimos 6 meses."))
        self.chart = CashflowChart()
        self.add(self.chart)
        self.add(action_button("Atualizar indicadores", lambda *_: self.refresh(), primary=True))
        self.refresh()

    def on_show(self):
        self.refresh()

    def refresh(self):
        try:
            s = self.app.services.dashboard.summary()
            proj = self.app.services.dashboard.projection()
        except Exception as exc:
            self.info.text = f"Indicadores indisponíveis: {exc}"
            self.chart.set_data([])
            return
        self.kpis["balance"].set_value(format_brl(s["balance_cents"]))
        self.kpis["receivables"].set_value(format_brl(s["receivables_open_cents"]))
        self.kpis["payables"].set_value(format_brl(s["payables_open_cents"]))
        self.kpis["received"].set_value(format_brl(s["received_this_month_cents"]))
        self.kpis["paid"].set_value(format_brl(s["paid_this_month_cents"]))
        lines = [
            f"Vencidos a receber: {format_brl(s['overdue_receivables_cents'])}  ·  vencidos no total: {s['overdue_count']} lançamento(s)",
            f"Vendas confirmadas (total): {format_brl(s['sales_confirmed_cents'])}",
            f"Compras confirmadas (total): {format_brl(s['purchases_confirmed_cents'])}",
            f"Cadastros ativos: {s['parties_count']}   Produtos/serviços: {s['products_count']}",
            f"Oportunidades abertas: {s['open_opportunities']}",
            f"Valor do estoque (custo): {format_brl(s.get('stock_value_cents', 0))}  ·  estoque baixo: {s['low_stock_count']}",
            f"Projetos ativos: {s.get('active_projects_count', 0)}  ·  tarefas vencidas: {s.get('overdue_tasks_count', 0)}"
            f"  ·  atividades vencidas: {s.get('overdue_activities_count', 0)}",
            "",
            "Projeção de caixa por vencimento:",
        ]
        for p in proj[:8]:
            lines.append(
                f"  {p['date']}: receber {format_brl(p['receivables_cents'])}"
                f" · pagar {format_brl(p['payables_cents'])}"
                f" · saldo projetado {format_brl(p['projected_balance_cents'])}"
            )
        self.info.text = "\n".join(lines)
        self.chart.set_data(self.app.services.dashboard.cashflow_by_month())


class FormListScreen(BaseScreen):
    """Tela genérica formulário+lista usada por cadastros e financeiro.

    fields: [(chave, rótulo, hint)]
    loader(app, search)->rows(dict) ; saver(app, values, editing_id)->id
    formatter(row)->str ; deleter(app, id) ; extra_actions: [(texto, fn(screen, id))]
    """

    def __init__(self, app, title, fields, loader, saver, formatter, deleter=None, extra_actions=(), extra_widgets=(), **kw):
        super().__init__(app, title, **kw)
        self.fields = fields
        self.loader = loader
        self.saver = saver
        self.formatter = formatter
        self.deleter = deleter
        self.extra_actions = extra_actions
        self.editing_id = None
        self.inputs = {}
        form = Card()
        for key, label, hint in fields:
            inp = text_input(hint)
            inp.bind(on_text_validate=lambda *_: self._save())
            self.inputs[key] = inp
            form.add_widget(FieldRow(label, inp))
        self.add(form)
        self.search_inp = text_input("Pesquisar…")
        self.search_inp.bind(on_text_validate=lambda *_: self.refresh())
        self.add(self.search_inp)
        for w in extra_widgets:
            self.add(w)
        buttons = [action_button("Salvar / Novo", lambda *_: self._save(), primary=True)]
        buttons.append(action_button("Pesquisar", lambda *_: self.refresh()))
        buttons.append(action_button("Limpar", lambda *_: self._clear()))
        if deleter:
            buttons.append(action_button("Arquivar/Excluir selecionado", lambda *_: self._delete_selected()))
        for text, fn in extra_actions:
            buttons.append(action_button(text, partial(lambda *_a, f=fn: f(self, self.editing_id))))
        self.add(ButtonRow(*buttons))
        self.msg = message_label()
        self.add(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.add(self.list_box)
        self.refresh()

    def on_show(self):
        self.refresh()

    def _values(self):
        return {k: inp.text.strip() for k, inp in self.inputs.items()}

    def _clear(self):
        for inp in self.inputs.values():
            inp.text = ""
        self.editing_id = None

    def _save(self):
        try:
            self.saver(self.app, self._values(), self.editing_id)
            self.msg.text = "Salvo com sucesso."
            self._clear()
            self.refresh()
        except Exception as exc:  # feedback visível, nunca silencioso
            self.msg.text = f"Erro: {exc}"

    def _select(self, row):
        self.editing_id = row.get("_id")
        for k, inp in self.inputs.items():
            if k in row:
                inp.text = "" if row[k] is None else str(row[k])
        self._highlight()

    def _delete_selected(self):
        if not self.deleter:
            return
        if not self.editing_id:
            self.msg.text = "Selecione um registro na lista antes de excluir/arquivar."
            return
        try:
            self.deleter(self.app, self.editing_id)
            self.msg.text = "Excluído/arquivado."
            self._clear()
            self.refresh()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def refresh(self):
        self.list_box.clear_widgets()
        try:
            rows = self.loader(self.app, self.search_inp.text.strip())
        except Exception as exc:
            self.msg.text = f"Erro ao carregar: {exc}"
            return
        if not rows:
            self.list_box.add_widget(wrap_label("Nenhum registro encontrado.", size=sp(13), color=CURRENT["muted"]))
        for row in rows:
            b = action_button(self.formatter(row), partial(lambda *_a, r=row: self._select(r)))
            b._row_id = row.get("_id")
            self.list_box.add_widget(b)
        self._highlight()

    def _highlight(self):
        """Marca visualmente o registro selecionado na lista."""
        for b in self.list_box.children:
            rid = getattr(b, "_row_id", None)
            if rid is None:
                continue
            active = rid == self.editing_id
            b.background_color = PRIMARY if active else CURRENT["surface_alt"]
            b.color = (1, 1, 1, 1) if active else CURRENT["text"]


class CalculatorScreen(BaseScreen):
    KINDS = (
        "Margem sobre preço",
        "Markup sobre custo",
        "Preço por markup",
        "Preço por margem",
        "Desconto",
        "Acréscimo",
        "Comissão",
        "Juros simples",
        "Juros compostos",
        "Ponto de equilíbrio",
        "Parcela de financiamento (Price)",
    )

    def __init__(self, app, **kw):
        super().__init__(app, "Calculadoras profissionais", **kw)
        self.kind = selector(text=self.KINDS[0], values=list(self.KINDS), size_hint_y=None, height=dp(42))
        self.add(self.kind)
        self.a = text_input("Valor A (preço, custo, valor, base ou principal)")
        self.b = text_input("Valor B (custo, % ou custo variável)")
        self.c = text_input("Valor C (custos fixos, períodos ou nº parcelas)")
        for lab, w in [("A:", self.a), ("B:", self.b), ("C:", self.c)]:
            self.add(FieldRow(lab, w, label_share=0.15))
        self.out = wrap_label("Informe os valores e toque em Calcular. Margem ≠ markup.", size=sp(16))
        self.add(self.out)
        self.add(action_button("Calcular", lambda *_: self._calc(), primary=True))

    def _calc(self):
        try:
            a = parse_decimal(self.a.text)
            b = parse_decimal(self.b.text)
            c = parse_decimal(self.c.text)
            k = self.kind.text
            if k == "Margem sobre preço":
                r = f"Margem: {margin_pct(a, b)}%  (markup equivalente: {markup_pct(a, b)}%)"
            elif k == "Markup sobre custo":
                r = f"Markup: {markup_pct(a, b)}%  (margem equivalente: {margin_pct(a, b)}%)"
            elif k == "Preço por markup":
                r = f"Preço de venda: R$ {price_from_markup(a, b)}"
            elif k == "Preço por margem":
                r = f"Preço de venda: R$ {price_from_margin(a, b)}"
            elif k == "Desconto":
                r = f"Valor com desconto: R$ {apply_discount(a, b)}"
            elif k == "Acréscimo":
                r = f"Valor com acréscimo: R$ {apply_surcharge(a, b)}"
            elif k == "Comissão":
                r = f"Comissão: R$ {commission_amount(a, b)}"
            elif k == "Juros simples":
                r = f"Juros simples: R$ {simple_interest(a, b, int(c))}"
            elif k == "Juros compostos":
                r = f"Juros compostos: R$ {compound_interest(a, b, int(c))}"
            elif k == "Ponto de equilíbrio":
                r = f"Ponto de equilíbrio: {break_even_units(c, a, b)} unidades/mês"
            else:
                r = f"Parcela mensal: R$ {financing_payment(a, b, int(c))}"
            self.out.text = r
        except Exception as exc:
            self.out.text = f"Erro: {exc}"


class LibraryScreen(BaseScreen):
    """Catálogo oficial (somente leitura) + cópias editáveis do usuário.

    Fluxo completo: pesquisar/filtrar -> pré-visualizar -> usar (cria cópia
    editável), duplicar, favoritar, exportar Markdown; as cópias podem ser
    editadas, duplicadas, exportadas e excluídas.
    """

    def __init__(self, app, kind, title, **kw):
        super().__init__(app, title, **kw)
        self.kind = kind
        self._user_area = "Meus templates" if kind == "templates" else "Meus kits"
        self._item_word = "Template" if kind == "templates" else "Kit"
        self.search_inp = text_input("Pesquisar por nome, descrição ou conteúdo…")
        self.search_inp.bind(on_text_validate=lambda *_: self.refresh())
        self.add(self.search_inp)
        self.cat = selector(text="Todas", values=["Todas"] + app.services.library.categories(kind))
        self.add(self.cat)
        self.add(
            ButtonRow(
                action_button("Pesquisar", lambda *_: self.refresh(), primary=True),
                action_button("Limpar filtros", lambda *_: self._clear()),
            )
        )
        self.dest_inp = text_input("Pasta de exportação (.md)")
        self.dest_inp.text = str(app.default_export_dir)
        self.add(FieldRow("Exportar para:", self.dest_inp))
        self.add(
            ButtonRow(
                action_button("Exportar TODOS os .md (oficiais + meus)", lambda *_: self._export_all(), primary=True),
            )
        )
        self.msg = message_label()
        self.add(self.msg)
        self.add(section("Catálogo oficial"))
        self.official_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.official_box.bind(minimum_height=self.official_box.setter("height"))
        self.add(self.official_box)
        self.add(section(f"{self._user_area} (editáveis)"))
        self.user_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.user_box.bind(minimum_height=self.user_box.setter("height"))
        self.add(self.user_box)
        self.refresh()

    def on_show(self):
        self.refresh()

    def _clear(self):
        self.search_inp.text = ""
        self.cat.text = "Todas"
        self.refresh()

    def refresh(self):
        search = self.search_inp.text.strip()
        cat = None if self.cat.text == "Todas" else self.cat.text
        self._fill_official(search, cat)
        self._fill_user(search, cat)

    def _fill_official(self, search, cat):
        self.official_box.clear_widgets()
        items = self.app.services.library.list_items(self.kind, category=cat, search=search)
        if not items:
            self.official_box.add_widget(wrap_label("Nenhum item oficial para os filtros.", size=sp(12), color=CURRENT["muted"]))
            return
        for it in items:
            star = "★ " if it.get("favorite") else ""
            self.official_box.add_widget(
                action_button(
                    f"{star}{it['name']}  [{it.get('category', '')}]",
                    partial(lambda *_a, i=it: self._open_official(i)),
                )
            )
            if it.get("description"):
                self.official_box.add_widget(wrap_label(it["description"], size=sp(12), color=CURRENT["muted"]))

    def _fill_user(self, search, cat=None):
        self.user_box.clear_widgets()
        items = self.app.services.library.list_user_templates(search=search, category=cat, source_kind=self.kind)
        if not items:
            self.user_box.add_widget(
                wrap_label(
                    "Nenhuma cópia sua ainda. Abra um item oficial e use “Usar” para criar uma versão editável.",
                    size=sp(12),
                    color=CURRENT["muted"],
                )
            )
            return
        for it in items:
            self.user_box.add_widget(
                action_button(
                    f"{it['name']}  ·  atualizado {it['updated_at'][:16]}",
                    partial(lambda *_a, i=it: self._edit_user(i)),
                )
            )

    def _popup(self, title, content_widget, actions):
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        box.add_widget(content_widget)
        popup = Popup(
            title=title,
            content=box,
            size_hint=(0.94, 0.92),
            background_color=CURRENT["surface"],
            title_color=CURRENT["text"],
            separator_color=PRIMARY,
        )
        box.add_widget(ButtonRow(*actions(popup)))
        popup.open()
        return popup

    def _open_official(self, it):
        try:
            content = self.app.services.library.get_content(self.kind, it["id"])
        except Exception as exc:
            content = f"Erro: {exc}"
        scroll = BodyScroll()
        scroll.body.add_widget(MarkdownBody(content))

        def actions(popup):
            return [
                action_button("Usar (criar cópia editável)", lambda *_: (self._use(it), popup.dismiss()), primary=True),
                action_button("Duplicar", lambda *_: (self._duplicate_official(it), popup.dismiss())),
                action_button("Favoritar/desfavoritar", lambda *_: (self._fav(it), popup.dismiss())),
                action_button("Exportar .md", lambda *_: (self._export_official(it), popup.dismiss())),
                action_button("Fechar", lambda *_: popup.dismiss()),
            ]

        self._popup(it["name"], scroll, actions)

    def _edit_user(self, it):
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        name_inp = text_input("Nome")
        name_inp.text = it["name"]
        content_inp = text_input("Conteúdo", multiline=True)
        content_inp.text = it["content"]
        content_inp.size_hint_y = 1
        content_inp.height = dp(160)
        content_inp.padding = (dp(6), dp(6))
        box.add_widget(name_inp)
        box.add_widget(content_inp)

        def actions(popup):
            def save():
                try:
                    self.app.services.library.update_user_template(it["id"], name=name_inp.text, content=content_inp.text)
                    self.msg.text = f"{self._item_word} salvo."
                    self.refresh()
                except Exception as exc:
                    self.msg.text = f"Erro: {exc}"

            return [
                action_button("Salvar", lambda *_: (save(), popup.dismiss()), primary=True),
                action_button("Exportar .md", lambda *_: (self._export_user(it["id"]), popup.dismiss())),
                action_button("Duplicar", lambda *_: (self._duplicate_user(it["id"]), popup.dismiss())),
                action_button("Excluir", lambda *_: (self._delete_user(it["id"]), popup.dismiss()), danger=True),
                action_button("Fechar", lambda *_: popup.dismiss()),
            ]

        self._popup(it["name"], box, actions)

    # -- ações ------------------------------------------------------------
    def _use(self, it):
        try:
            uid = self.app.services.library.use_item(self.kind, it["id"])
            self.msg.text = f"Cópia editável criada em “{self._user_area}” ({uid[:8]})."
            self.refresh()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _duplicate_official(self, it):
        try:
            self.app.services.library.use_item(self.kind, it["id"], name=f"{it['name']} (duplicado)")
            self.msg.text = f"Duplicado em “{self._user_area}”."
            self.refresh()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _duplicate_user(self, uid):
        try:
            self.app.services.library.duplicate_user_template(uid)
            self.msg.text = "Cópia duplicada."
            self.refresh()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _delete_user(self, uid):
        try:
            self.app.services.library.delete_user_template(uid)
            self.msg.text = f"{self._item_word} excluído."
            self.refresh()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _fav(self, it):
        try:
            on = self.app.services.library.toggle_favorite(self.kind, it["id"])
            self.msg.text = "Favorito marcado." if on else "Favorito removido."
            self.refresh()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _dest(self) -> Path:
        dest = Path(self.dest_inp.text.strip() or self.app.default_export_dir)
        if dest.exists() and not dest.is_dir():
            raise ValueError(f"destino não é um diretório: {dest}")
        dest.mkdir(parents=True, exist_ok=True)
        return dest

    def _export_official(self, it):
        try:
            out = self.app.services.library.export_item(self.kind, it["id"], self._dest())
            self.msg.text = f"Exportado: {out}"
        except Exception as exc:
            self.msg.text = f"Erro ao exportar: {exc}"

    def _export_user(self, uid):
        try:
            out = self.app.services.library.export_user_template(uid, self._dest())
            self.msg.text = f"Exportado: {out}"
        except Exception as exc:
            self.msg.text = f"Erro ao exportar: {exc}"

    def _export_all(self):
        try:
            report = self.app.services.library.export_all(self._dest())
            total = sum(len(v) for v in report.values())
            self.msg.text = (
                f"Exportados {total} arquivos .md: {len(report['official_templates'])} templates, "
                f"{len(report['official_kits'])} kits e {len(report['user_copies'])} cópia(s) sua(s) em {self._dest()}."
            )
        except Exception as exc:
            self.msg.text = f"Erro ao exportar: {exc}"


class SettingsScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Configurações, dados e backup", **kw)
        self.msg = message_label()
        self.theme_spinner = selector(text=enum_label("theme", app.theme_name), values=choices("theme"), size_hint_y=None, height=dp(42))
        theme_row = FieldRow("Tema:", self.theme_spinner)
        self.add(theme_row)
        self.add(
            action_button(
                "Aplicar tema",
                lambda *_: app.apply_theme(normalize_choice("theme", self.theme_spinner.text, default="light")),
                primary=True,
            )
        )
        self.add(wrap_label(f"Banco de dados local: {app.db_path}", size=sp(13)))
        self.add(section("Exportação / backup"))
        self.path_inp = text_input(str(app.default_export_dir))
        self.add(FieldRow("Pasta:", self.path_inp))
        self.add(
            ButtonRow(
                action_button("Exportar clientes CSV", lambda *_: self._export("parties")),
                action_button("Exportar produtos CSV", lambda *_: self._export("products")),
                action_button("Backup ZIP completo", lambda *_: self._backup(), primary=True),
            )
        )
        self.add(section("Importar dados (CSV, JSON, ODS, XLSX, XML)"))
        self.import_entity = selector(text=choices("import_entity")[0], values=choices("import_entity"))
        self.import_path = text_input("Caminho completo do arquivo…")
        self.add(FieldRow("Entidade:", self.import_entity))
        self.add(self.import_path)
        self.add(
            ButtonRow(
                action_button("Pré-visualizar", lambda *_: self._preview_import()),
                action_button("Aplicar importação", lambda *_: self._apply_import(), primary=True),
            )
        )
        self.add(section("Restaurar backup"))
        self.add(action_button("Restaurar ZIP do caminho acima", lambda *_: self._confirm_restore()))
        self.add(section("Integridade do banco"))
        self.add(action_button("Verificar integridade", lambda *_: self._check()))
        self.add(self.msg)
        try:
            from importlib.metadata import version

            versao = version("korvetlia-community")
        except Exception:
            versao = "dev"
        self.add(BrandLogo(height=dp(56)))
        self.add(wrap_label(f"v{versao} · licença MIT · offline-first · pt-BR", size=sp(12), color=CURRENT["muted"]))

    def _dir(self):
        from pathlib import Path

        d = Path(self.path_inp.text.strip() or ".")
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _export(self, entity):
        try:
            from datetime import datetime

            dest = self._dir() / f"{entity}-{datetime.now():%Y%m%d-%H%M%S}.csv"
            self.app.services.import_export.export_csv(entity, dest)
            self.msg.text = f"Exportado: {dest}"
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _backup(self):
        try:
            from datetime import datetime

            dest = self._dir() / f"backup-{datetime.now():%Y%m%d-%H%M%S}.zip"
            self.app.services.import_export.export_backup_zip(dest)
            self.msg.text = f"Backup criado: {dest} (inclui manifesto SHA-256)"
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _check(self):
        self.msg.text = f"integrity_check: {self.app.db.integrity_check()}"

    def _preview_import(self):
        try:
            entity = normalize_choice("import_entity", self.import_entity.text, default="parties")
            rep = self.app.services.import_export.preview_import(entity, self.import_path.text.strip())
            self.msg.text = (
                f"Prévia: {rep['total']} linha(s), {rep['valid']} válida(s), "
                f"{len(rep['errors'])} erro(s), {len(rep['duplicates'])} duplicado(s)."
            )
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _apply_import(self):
        try:
            entity = normalize_choice("import_entity", self.import_entity.text, default="parties")
            rep = self.app.services.import_export.apply_import(entity, self.import_path.text.strip(), skip_duplicates=True)
            self.msg.text = f"Importado: {rep['inserted']} registro(s); {rep['skipped_duplicates']} duplicado(s) ignorado(s)."
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _confirm_restore(self):
        path = self.import_path.text.strip()
        if not path:
            self.msg.text = "Informe o caminho do ZIP de backup no campo acima."
            return
        box = BoxLayout(orientation="vertical", spacing=dp(8))
        box.add_widget(
            wrap_label(
                "A restauração SUBSTITUI os dados atuais pelos do backup. "
                "Uma cópia de segurança do estado atual é criada antes. Continuar?",
            )
        )
        popup = Popup(
            title="Restaurar backup",
            content=box,
            size_hint=(0.92, 0.5),
            background_color=CURRENT["surface"],
            title_color=CURRENT["text"],
            separator_color=PRIMARY,
        )
        box.add_widget(
            ButtonRow(
                action_button("Cancelar", lambda *_: popup.dismiss()),
                action_button(
                    "Restaurar agora",
                    lambda *_: (popup.dismiss(), self._restore(path)),
                    primary=True,
                    danger=True,
                ),
            )
        )
        popup.open()

    def _restore(self, path):
        try:
            from datetime import datetime

            safety = self._dir() / f"pre-restore-{datetime.now():%Y%m%d-%H%M%S}.zip"
            self.app.services.import_export.export_backup_zip(safety)
            manifest = self.app.services.import_export.restore_backup_zip(path)
            self.msg.text = f"Backup restaurado (esquema {manifest.get('schema_version')}). Cópia do estado anterior: {safety}"
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"


def build_party_screen(app):
    def save(app_, v, eid):
        kw = {k: v[k] for k in ("document", "email", "phone", "city", "state", "origin", "tags", "notes") if v.get(k) is not None}
        kind = normalize_choice("party_kind", v.get("kind"), default="customer")
        if eid:
            app_.services.crm.update_party(eid, name=v["name"], kind=kind, **kw)
        else:
            app_.services.crm.create_party(v["name"], kind=kind, **kw)

    return FormListScreen(
        app,
        "CRM — Clientes, fornecedores, leads e empresas",
        [
            ("name", "Nome*", "Nome completo/razão social"),
            ("kind", "Tipo", "Cliente, fornecedor, lead, empresa, pessoa ou parceiro"),
            ("document", "Documento", "CPF/CNPJ (texto)"),
            ("email", "E-mail", ""),
            ("phone", "Telefone", ""),
            ("city", "Cidade", ""),
            ("state", "UF", ""),
            ("origin", "Origem", "Indicação, site…"),
            ("tags", "Etiquetas", "separadas por ,"),
            ("notes", "Observações", ""),
        ],
        loader=lambda a, s: [
            {**r, "_id": r["id"], "kind": enum_label("party_kind", r["kind"])} for r in a.services.crm.list_parties(search=s)
        ],
        saver=save,
        formatter=lambda r: f"{r['name']} — {r['kind']} — {r.get('document', '')} — {r.get('email', '')}",
        deleter=lambda a, pid: a.services.crm.archive_party(pid),
    )


def build_product_screen(app):
    def save(app_, v, eid):
        price = parse_money_cents(v.get("price", "0"))
        cost = parse_money_cents(v.get("cost", "0"))
        kind = normalize_choice("product_kind", v.get("kind"), default="product")
        if eid:
            app_.services.catalog.update_product(
                eid,
                name=v["name"],
                sku=v["sku"],
                kind=kind,
                unit=v.get("unit") or "un",
                price_cents=price,
                cost_cents=cost,
                min_stock_milli=parse_qty_milli(v.get("min_stock", "0") or "0"),
            )
            prod = app_.services.catalog.get_product(eid)
            if prod and prod["kind"] == "product" and v.get("stock", "").strip():
                desired = parse_qty_milli(v["stock"])
                if desired != prod["stock_milli"]:
                    app_.services.catalog.adjust_stock(eid, "adjust", desired, notes="Ajuste pela tela de produtos")
        else:
            app_.services.catalog.create_product(
                v["sku"],
                v["name"],
                kind=kind,
                price_cents=price,
                cost_cents=cost,
                unit=v.get("unit") or "un",
                stock_milli=parse_qty_milli(v.get("stock", "0") or "0") if kind == "product" else 0,
                min_stock_milli=parse_qty_milli(v.get("min_stock", "0") or "0"),
            )

    return FormListScreen(
        app,
        "Produtos e serviços (estoque)",
        [
            ("sku", "SKU*", "Código único"),
            ("name", "Nome*", ""),
            ("kind", "Tipo", "Produto ou serviço"),
            ("unit", "Unidade", "un, h, kg…"),
            ("price", "Preço (R$)", "0,00"),
            ("cost", "Custo (R$)", "0,00"),
            ("stock", "Estoque atual", "0"),
            ("min_stock", "Estoque mínimo", "alerta de estoque baixo (0 = sem alerta)"),
        ],
        loader=lambda a, s: [
            {
                **r,
                "_id": r["id"],
                "kind": enum_label("product_kind", r["kind"]),
                "price": format_brl(r["price_cents"]),
                "cost": format_brl(r["cost_cents"]),
                "stock": format_qty(r["stock_milli"]),
                "min_stock": format_qty(r["min_stock_milli"]),
            }
            for r in a.services.catalog.list_products(search=s)
        ],
        saver=save,
        formatter=lambda r: f"{r['sku']} — {r['name']} ({r['kind']}) — {r['price']} — estoque {r['stock_milli'] / 1000:g}",
        deleter=lambda a, pid: a.services.catalog.update_product(pid, active=0),
    )


def build_finance_screen(app):
    def save(app_, v, eid):
        if eid:
            raise ValueError("edição financeira é feita via baixa/estorno/cancelamento (histórico preservado)")
        app_.services.finance.create_entry(
            normalize_choice("finance_direction", v.get("direction"), default="receivable"),
            parse_money_cents(v["amount"]),
            description=v.get("description", ""),
            due_date=v.get("due_date", ""),
            competence_date=v.get("due_date", ""),
            party_id=None,
        )

    def settle(screen, eid):
        if not eid:
            screen.msg.text = "Selecione um lançamento na lista primeiro."
            return
        amt = parse_money_cents(screen.inputs["amount"].text or "0")
        accs = app.services.finance.list_accounts()
        if not accs:
            screen.msg.text = "Nenhuma conta financeira cadastrada."
            return
        try:
            account_id = screen.account_by_name.get(screen.account_spin.text) or accs[0]["id"]
            method_id = getattr(screen, "method_by_name", {}).get(getattr(getattr(screen, "method_spin", None), "text", ""))
            screen.app.services.finance.settle(eid, account_id, amt, payment_method_id=method_id)
            screen.msg.text = "Baixa registrada."
            screen.refresh()
        except Exception as exc:
            screen.msg.text = f"Erro: {exc}"

    def cancel(screen, eid):
        if not eid:
            screen.msg.text = "Selecione um lançamento primeiro."
            return
        try:
            screen.app.services.finance.cancel_entry(eid, "cancelado pela interface")
            screen.msg.text = "Lançamento cancelado (histórico preservado)."
            screen.refresh()
        except Exception as exc:
            screen.msg.text = f"Erro: {exc}"

    accounts = app.services.finance.list_accounts()
    account_by_name = {a["name"]: a["id"] for a in accounts}
    account_spin = selector(
        text=(accounts[0]["name"] if accounts else "(sem contas)"),
        values=[a["name"] for a in accounts] or ["(sem contas)"],
    )
    account_row = FieldRow("Conta p/ baixa:", account_spin)
    methods = app.services.finance.list_payment_methods()
    method_by_name = {m["name"]: m["id"] for m in methods}
    method_spin = selector(
        text=(next(iter(method_by_name)) if method_by_name else "(sem formas de pagamento)"),
        values=list(method_by_name) or ["(sem formas de pagamento)"],
        size_hint_y=None,
        height=dp(40),
    )
    method_row = FieldRow("Forma p/ baixa:", method_spin)
    screen = FormListScreen(
        app,
        "Financeiro — contas a receber/pagar e caixa",
        [
            ("direction", "Tipo", "A receber ou A pagar"),
            ("description", "Descrição", ""),
            ("amount", "Valor (R$)", "0,00"),
            ("due_date", "Vencimento", "AAAA-MM-DD"),
        ],
        loader=lambda a, s: [
            {
                **r,
                "_id": r["id"],
                "amount": format_brl(r["amount_cents"] - r["paid_cents"]),
                "direction": enum_label("finance_direction", r["direction"]),
            }
            for r in a.services.finance.list_entries(search=s)
        ],
        saver=save,
        formatter=lambda r: (
            f"{r['number']} — {r['direction']} — {r['description']}"
            f" — {format_brl(r['amount_cents'])} (pago {format_brl(r['paid_cents'])})"
            f" — {enum_label('finance_status', r['status'])}"
        ),
        extra_actions=[("Baixar valor do campo Valor", settle), ("Cancelar lançamento", cancel)],
        extra_widgets=[account_row, method_row],
    )
    screen.account_spin = account_spin
    screen.account_by_name = account_by_name
    screen.method_spin = method_spin
    screen.method_by_name = method_by_name
    return screen
