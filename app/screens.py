# SPDX-License-Identifier: MIT
"""Telas Kivy do Korvetlia Community — toda regra fica nos serviços (core/).

Nenhuma tela contém cálculo financeiro: apenas coleta entradas/saída e
chama serviços testados. Botão sem ação não é criado.
"""

from __future__ import annotations

from functools import partial

from kivy.graphics import Color, Line, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from app.theme import CURRENT_TEXT, PRIMARY
from core.calculations import (
    break_even_units,
    financing_payment,
    margin_pct,
    markup_pct,
    price_from_margin,
    price_from_markup,
)
from core.domain.money import format_brl, parse_money_cents, parse_qty_milli
from core.i18n import LOCALES
from core.i18n import t as tr


def _btn(text, on_press, primary=False):
    b = Button(text=text, size_hint_y=None, height=40)
    b.background_normal = ""
    b.background_down = ""
    b.background_color = PRIMARY if primary else (0.85, 0.88, 0.86, 1)
    b.color = (1, 1, 1, 1) if primary else (0.08, 0.10, 0.09, 1)
    b.bind(on_press=on_press)
    return b


def _input(hint="", password=False):
    return TextInput(hint_text=hint, multiline=False, size_hint_y=None, height=38, password=password)


def _label(text="", bold=False, size=15, color=None):
    lab = Label(
        text=text,
        size_hint_y=None,
        height=42 if len(text) < 80 else 64,
        valign="middle",
        font_size=size,
        bold=bold,
    )
    lab.text_size = (800, None)
    lab.color = color if color else CURRENT_TEXT[0]
    return lab


def _field_label(text, size_hint_x=0.28):
    lab = Label(text=text, size_hint_x=size_hint_x)
    lab.color = CURRENT_TEXT[0]
    lab.text_size = (lab.width, None)
    return lab


class BaseScreen(BoxLayout):
    def __init__(self, app, title, **kw):
        super().__init__(orientation="vertical", padding=12, spacing=8, **kw)
        self.app = app
        self.add_widget(_label(title, bold=True, size=20, color=PRIMARY[:3] + (1,)))


class CashflowChart(Widget):
    """Barras mensais de líquido de caixa (recebido − pago), dados reais do dashboard."""

    def __init__(self, **kw):
        super().__init__(size_hint_y=None, height=150, **kw)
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
            Color(0.55, 0.62, 0.58, 1)
            Line(points=[self.x, mid, self.x + self.width, mid], width=1)
            for i, d in enumerate(self.data):
                v = d["net_cents"]
                h = (self.height / 2 - 14) * abs(v) / peak
                bx = self.x + slot * i + (slot - bar_w) / 2
                Color(0x00 / 255, 0x8F / 255, 0x65 / 255, 1) if v >= 0 else Color(0.75, 0.22, 0.17, 1)
                Rectangle(pos=(bx, mid if v >= 0 else mid - h), size=(bar_w, max(h, 1)))


class DashboardScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Painel geral", **kw)
        self.info = Label(text="", valign="top", halign="left", size_hint_y=None, height=280)
        self.info.color = CURRENT_TEXT[0]
        self.info.bind(size=lambda inst, s: setattr(inst, "text_size", (max(s[0] - 8, 50), s[1])))
        self.add_widget(self.info)
        self.add_widget(_label("Fluxo líquido mensal (recebido − pago):", size=13, color=CURRENT_TEXT[0]))
        self.chart = CashflowChart()
        self.add_widget(self.chart)
        self.add_widget(_btn("Atualizar indicadores", lambda *_: self.refresh(), primary=True))
        self.add_widget(Label(size_hint_y=1))  # absorve o espaço restante abaixo do botão
        self.refresh()

    def refresh(self):
        s = self.app.services.dashboard.summary()
        proj = self.app.services.dashboard.projection()
        lines = [
            f"Saldo em contas: {format_brl(s['balance_cents'])}",
            f"A receber (em aberto): {format_brl(s['receivables_open_cents'])}",
            f"A pagar (em aberto): {format_brl(s['payables_open_cents'])}",
            f"Recebido no mês: {format_brl(s['received_this_month_cents'])}",
            f"Pago no mês: {format_brl(s['paid_this_month_cents'])}",
            f"Vencidos a receber: {format_brl(s['overdue_receivables_cents'])}  ·  vencidos no total: {s['overdue_count']} lançamento(s)",
            f"Vendas confirmadas (total): {format_brl(s['sales_confirmed_cents'])}",
            f"Compras confirmadas (total): {format_brl(s['purchases_confirmed_cents'])}",
            f"Cadastros ativos: {s['parties_count']}   Produtos/serviços: {s['products_count']}",
            f"Oportunidades abertas: {s['open_opportunities']}",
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
        form = BoxLayout(orientation="vertical", spacing=4, size_hint_y=None)
        for key, label, hint in fields:
            row = BoxLayout(spacing=6, size_hint_y=None, height=40)
            lab = _field_label(label, 0.28)
            inp = _input(hint)
            row.add_widget(lab)
            row.add_widget(inp)
            self.inputs[key] = inp
            form.add_widget(row)
        form.height = 42 * len(fields)
        self.add_widget(form)
        self.search_inp = _input("Pesquisar…")
        self.add_widget(self.search_inp)
        for w in extra_widgets:
            self.add_widget(w)
        btns = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns.add_widget(_btn("Salvar / Novo", lambda *_: self._save(), primary=True))
        btns.add_widget(_btn("Pesquisar", lambda *_: self.refresh()))
        btns.add_widget(_btn("Limpar", lambda *_: self._clear()))
        if deleter:
            btns.add_widget(_btn("Arquivar/Excluir selecionado", lambda *_: self._delete_selected()))
        for text, fn in extra_actions:
            btns.add_widget(_btn(text, partial(lambda *_a, f=fn: f(self, self.editing_id))))
        self.add_widget(btns)
        self.msg = _label("", size=13, color=PRIMARY[:3] + (1,))
        self.add_widget(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=2, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        scroll = ScrollView(size_hint_y=1)
        scroll.add_widget(self.list_box)
        self.add_widget(scroll)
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
        for row in rows:
            b = _btn(self.formatter(row)[:180], partial(lambda *_a, r=row: self._select(r)))
            b.bind(width=lambda inst, w: setattr(inst, "text_size", (max(w - 12, 60), None)))
            self.list_box.add_widget(b)


class CalculatorScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Calculadoras profissionais", **kw)
        self.kind = Spinner(
            text="Margem sobre preço",
            values=[
                "Margem sobre preço",
                "Markup sobre custo",
                "Preço por markup",
                "Preço por margem",
                "Ponto de equilíbrio",
                "Parcela de financiamento (Price)",
            ],
            size_hint_y=None,
            height=42,
        )
        self.add_widget(self.kind)
        self.a = _input("Valor A (preço ou custo)")
        self.b = _input("Valor B (custo, % ou custo variável)")
        self.c = _input("Valor C (custos fixos / nº parcelas)")
        for lab, w in [("A:", self.a), ("B:", self.b), ("C:", self.c)]:
            row = BoxLayout(spacing=6, size_hint_y=None, height=40)
            row.add_widget(_field_label(lab, 0.12))
            row.add_widget(w)
            self.add_widget(row)
        self.out = _label("Informe os valores e toque em Calcular. Margem ≠ markup.", size=16)
        self.add_widget(self.out)
        self.add_widget(_btn("Calcular", lambda *_: self._calc(), primary=True))

    def _calc(self):
        try:
            a = float(self.a.text.replace(",", ".") or 0)
            b = float(self.b.text.replace(",", ".") or 0)
            c = float(self.c.text.replace(",", ".") or 0)
            k = self.kind.text
            if k == "Margem sobre preço":
                r = f"Margem: {margin_pct(a, b)}%  (markup equivalente: {markup_pct(a, b)}%)"
            elif k == "Markup sobre custo":
                r = f"Markup: {markup_pct(a, b)}%  (margem equivalente: {margin_pct(a, b)}%)"
            elif k == "Preço por markup":
                r = f"Preço de venda: R$ {price_from_markup(a, b)}"
            elif k == "Preço por margem":
                r = f"Preço de venda: R$ {price_from_margin(a, b)}"
            elif k == "Ponto de equilíbrio":
                r = f"Ponto de equilíbrio: {break_even_units(c, a, b)} unidades/mês"
            else:
                r = f"Parcela mensal: R$ {financing_payment(a, b, int(c))}"
            self.out.text = r
        except Exception as exc:
            self.out.text = f"Erro: {exc}"


class LibraryScreen(BaseScreen):
    def __init__(self, app, kind, title, **kw):
        super().__init__(app, title, **kw)
        self.kind = kind
        self.search_inp = _input("Pesquisar na biblioteca…")
        self.add_widget(self.search_inp)
        cats = ["Todas"] + app.services.library.categories(kind)
        self.cat = Spinner(text="Todas", values=cats, size_hint_y=None, height=40)
        self.add_widget(self.cat)
        btns = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns.add_widget(_btn("Pesquisar", lambda *_: self.refresh(), primary=True))
        self.add_widget(btns)
        self.msg = _label("", size=13, color=PRIMARY[:3] + (1,))
        self.add_widget(self.msg)
        self.box = BoxLayout(orientation="vertical", spacing=4, size_hint_y=None)
        self.box.bind(minimum_height=self.box.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(self.box)
        self.add_widget(scroll)
        self.refresh()

    def refresh(self):
        self.box.clear_widgets()
        cat = None if self.cat.text == "Todas" else self.cat.text
        items = self.app.services.library.list_items(self.kind, category=cat, search=self.search_inp.text.strip())
        if not items:
            self.box.add_widget(_label("Nenhum item encontrado para os filtros."))
            return
        for it in items:
            star = "★ " if it.get("favorite") else ""
            self.box.add_widget(
                _btn(
                    f"{star}{it['id']} — {it['name']} [{it.get('category', '')}]",
                    partial(lambda *_a, i=it: self._open(i)),
                )
            )
            self.box.add_widget(_btn("Favoritar / desfavoritar", partial(lambda *_a, i=it: self._fav(i))))
            self.box.add_widget(_btn("Exportar .md", partial(lambda *_a, i=it: self._export(i))))

    def _export(self, it):
        try:
            from pathlib import Path

            dest = Path(self.app.default_export_dir)
            dest.mkdir(parents=True, exist_ok=True)
            out = self.app.services.library.export_item(self.kind, it["id"], dest)
            self.msg.text = f"Exportado: {out}"
        except Exception as exc:
            self.msg.text = f"Erro ao exportar: {exc}"

    def _fav(self, it):
        self.app.services.library.toggle_favorite(self.kind, it["id"])
        self.refresh()

    def _open(self, it):
        try:
            content = self.app.services.library.get_content(self.kind, it["id"])
        except Exception as exc:
            content = f"Erro: {exc}"
        lab = Label(text=content, valign="top", halign="left")
        lab.color = CURRENT_TEXT[0]
        lab.bind(width=lambda inst, w: setattr(inst, "text_size", (max(w - 8, 50), None)))
        scroll = ScrollView()
        scroll.add_widget(lab)
        pop = Popup(title=it["name"], content=scroll, size_hint=(0.92, 0.9))
        pop.open()


class SettingsScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Configurações, dados e backup", **kw)
        self.msg = _label("", size=13, color=PRIMARY[:3] + (1,))
        self.theme_spinner = Spinner(text=app.theme_name, values=["light", "dark", "auto"], size_hint_y=None, height=42)
        row = BoxLayout(size_hint_y=None, height=44, spacing=6)
        row.add_widget(_field_label("Tema:", 0.3))
        row.add_widget(self.theme_spinner)
        row.add_widget(_btn("Aplicar tema", lambda *_: app.apply_theme(self.theme_spinner.text), primary=True))
        self.add_widget(row)
        self.locale_spinner = Spinner(text=getattr(app, "locale_name", "pt-BR"), values=list(LOCALES), size_hint_y=None, height=42)
        row2 = BoxLayout(size_hint_y=None, height=44, spacing=6)
        row2.add_widget(_field_label(tr("settings.locale", getattr(app, "locale_name", "pt-BR")), 0.3))
        row2.add_widget(self.locale_spinner)
        row2.add_widget(_btn("Aplicar idioma", lambda *_: app.apply_locale(self.locale_spinner.text), primary=True))
        self.add_widget(row2)
        self.add_widget(_label(f"Banco de dados local: {app.db_path}"))
        self.add_widget(_label("Exportação / backup (pasta):"))
        self.path_inp = _input(str(app.default_export_dir))
        self.add_widget(self.path_inp)
        btns = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns.add_widget(_btn("Exportar clientes CSV", lambda *_: self._export("parties")))
        btns.add_widget(_btn("Exportar produtos CSV", lambda *_: self._export("products")))
        btns.add_widget(_btn("Backup ZIP completo", lambda *_: self._backup(), primary=True))
        self.add_widget(btns)
        self.add_widget(_label("Integridade do banco:"))
        btns2 = BoxLayout(spacing=6, size_hint_y=None, height=44)
        btns2.add_widget(_btn("Verificar integridade", lambda *_: self._check()))
        self.add_widget(btns2)
        self.add_widget(self.msg)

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


def build_party_screen(app):
    def save(app_, v, eid):
        kw = {k: v[k] for k in ("document", "email", "phone", "city", "state", "origin", "tags", "notes") if v.get(k) is not None}
        if eid:
            app_.services.crm.update_party(eid, name=v["name"], kind=v.get("kind") or "customer", **kw)
        else:
            app_.services.crm.create_party(v["name"], kind=v.get("kind") or "customer", **kw)

    return FormListScreen(
        app,
        "CRM — Clientes, fornecedores, leads e empresas",
        [
            ("name", "Nome*", "Nome completo/razão social"),
            ("kind", "Tipo", "customer|supplier|lead|company|person"),
            ("document", "Documento", "CPF/CNPJ (texto)"),
            ("email", "E-mail", ""),
            ("phone", "Telefone", ""),
            ("city", "Cidade", ""),
            ("state", "UF", ""),
            ("origin", "Origem", "Indicação, site…"),
            ("tags", "Etiquetas", "separadas por ,"),
            ("notes", "Observações", ""),
        ],
        loader=lambda a, s: [{**r, "_id": r["id"]} for r in a.services.crm.list_parties(search=s)],
        saver=save,
        formatter=lambda r: f"{r['name']} — {r['kind']} — {r.get('document', '')} — {r.get('email', '')}",
        deleter=lambda a, pid: a.services.crm.archive_party(pid),
    )


def build_product_screen(app):
    def save(app_, v, eid):
        price = parse_money_cents(v.get("price", "0"))
        cost = parse_money_cents(v.get("cost", "0"))
        if eid:
            app_.services.catalog.update_product(eid, name=v["name"], sku=v["sku"], price_cents=price, cost_cents=cost)
        else:
            app_.services.catalog.create_product(
                v["sku"],
                v["name"],
                kind=(v.get("kind") or "product").strip() or "product",
                price_cents=price,
                cost_cents=cost,
                unit=v.get("unit") or "un",
                stock_milli=parse_qty_milli(v.get("stock", "0")) if (v.get("kind") or "product") == "product" else 0,
            )

    return FormListScreen(
        app,
        "Produtos e serviços (estoque)",
        [
            ("sku", "SKU*", "Código único"),
            ("name", "Nome*", ""),
            ("kind", "Tipo", "product|service"),
            ("unit", "Unidade", "un, h, kg…"),
            ("price", "Preço (R$)", "0,00"),
            ("cost", "Custo (R$)", "0,00"),
            ("stock", "Estoque atual", "0"),
        ],
        loader=lambda a, s: [
            {**r, "_id": r["id"], "price": format_brl(r["price_cents"]), "cost": format_brl(r["cost_cents"])}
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
            v.get("direction") or "receivable",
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
            method_id = getattr(screen, "method_by_name", {}).get(getattr(getattr(screen, "method_spin", None), "text", ""))
            screen.app.services.finance.settle(eid, accs[0]["id"], amt, payment_method_id=method_id)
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

    methods = app.services.finance.list_payment_methods()
    method_by_name = {m["name"]: m["id"] for m in methods}
    method_spin = Spinner(
        text=(next(iter(method_by_name)) if method_by_name else "(sem formas de pagamento)"),
        values=list(method_by_name) or ["(sem formas de pagamento)"],
        size_hint_y=None,
        height=40,
    )
    method_row = BoxLayout(spacing=6, size_hint_y=None, height=42)
    method_row.add_widget(_field_label("Forma p/ baixa:", 0.28))
    method_row.add_widget(method_spin)
    screen = FormListScreen(
        app,
        "Financeiro — contas a receber/pagar e caixa",
        [
            ("direction", "Tipo", "receivable|payable"),
            ("description", "Descrição", ""),
            ("amount", "Valor (R$)", "0,00"),
            ("due_date", "Vencimento", "AAAA-MM-DD"),
        ],
        loader=lambda a, s: [{**r, "_id": r["id"]} for r in a.services.finance.list_entries(search=s)],
        saver=save,
        formatter=lambda r: (
            f"{r['number']} — {r['direction']} — {r['description']}"
            f" — {format_brl(r['amount_cents'])} (pago {format_brl(r['paid_cents'])}) — {r['status']}"
        ),
        extra_actions=[("Baixar valor do campo Valor", settle), ("Cancelar lançamento", cancel)],
        extra_widgets=[method_row],
    )
    screen.method_spin = method_spin
    screen.method_by_name = method_by_name
    return screen
