# SPDX-License-Identifier: MIT
"""Telas de Relatórios gerenciais (DRE, metas, pipeline) e Documentos anexos."""

from __future__ import annotations

from datetime import date
from functools import partial
from pathlib import Path

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup

from app.screens import BaseScreen
from app.theme import CURRENT, PRIMARY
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
from core.domain.money import format_brl
from core.i18n import enum_label


class ReportsScreen(BaseScreen):
    """DRE gerencial por competência, metas de vendas, pipeline e estoque."""

    def __init__(self, app, **kw):
        super().__init__(app, "Relatórios gerenciais", **kw)
        today = date.today()
        self.start_inp = text_input("AAAA-MM-DD", text=today.replace(day=1).isoformat())
        self.end_inp = text_input("AAAA-MM-DD", text=today.isoformat())
        form = Card()
        form.add_widget(FieldRow("Data inicial:", self.start_inp))
        form.add_widget(FieldRow("Data final:", self.end_inp))
        self.add(form)
        self.add(
            ButtonRow(
                action_button("Gerar relatórios", lambda *_: self.refresh(), primary=True),
            )
        )
        self.msg = message_label()
        self.add(self.msg)
        self.result_box = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        self.result_box.bind(minimum_height=self.result_box.setter("height"))
        self.add(self.result_box)
        self.refresh()

    def on_show(self):
        self.refresh()

    def _render_block(self, title: str, lines: list[str], subtitle: str = ""):
        card = Card()
        card.add_widget(SectionHeader(title, subtitle))
        card.add_widget(wrap_label("\n".join(lines), size=sp(13)))
        self.result_box.add_widget(card)

    def refresh(self):
        self.result_box.clear_widgets()
        start = self.start_inp.text.strip()
        end = self.end_inp.text.strip()
        try:
            dre = self.app.services.finance.income_statement(start, end)
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
            return
        self.msg.text = ""
        lines = [
            f"Receitas (competência): {format_brl(dre['revenue_cents'])}",
            f"Despesas (competência): {format_brl(dre['expense_cents'])}",
            f"Resultado gerencial: {format_brl(dre['result_cents'])}",
            f"Margem gerencial: {dre['margin_pct']:.2f}%",
            "",
            "Receitas por categoria:",
        ]
        for row in dre["revenue_by_category"][:10]:
            lines.append(f"  {row['category']}: {format_brl(row['amount_cents'])}")
        lines.append("Despesas por categoria:")
        for row in dre["expense_by_category"][:10]:
            lines.append(f"  {row['category']}: {format_brl(row['amount_cents'])}")
        self._render_block("DRE gerencial por competência", lines, "Relatório interno; não substitui demonstrações contábeis oficiais.")

        period = start[:7]
        try:
            goal = self.app.services.sales.goal_progress(period)
            goal_lines = [
                f"Período: {period}",
                f"Meta da equipe: {format_brl(goal['target_cents'])}",
                f"Realizado (vendas confirmadas/pagas): {format_brl(goal['achieved_cents'])}",
                f"Progresso: {goal['pct']:.2f}%  ·  falta: {format_brl(goal['remaining_cents'])}",
            ]
        except Exception as exc:
            goal_lines = [f"Metas indisponíveis para {period}: {exc}"]
        self._render_block("Meta de vendas do mês", goal_lines)

        pipe = self.app.services.crm.pipeline_summary()
        self._render_block(
            "Pipeline comercial",
            [
                f"Oportunidades abertas: {format_brl(pipe['open_value_cents'])}",
                f"Previsão ponderada (valor × probabilidade): {format_brl(pipe['weighted_expected_cents'])}",
                f"Ganhas: {pipe['won_count']} ({format_brl(pipe['won_value_cents'])})"
                f"  ·  perdidas: {pipe['lost_count']} ({format_brl(pipe['lost_value_cents'])})",
                f"Taxa de conversão: {pipe['win_rate_pct']:.2f}%",
            ],
        )

        catalog = self.app.services.catalog
        low = catalog.low_stock()
        self._render_block(
            "Estoque",
            [
                f"Valor gerencial do estoque (custo): {format_brl(catalog.stock_valuation_cents())}",
                f"Produtos em estoque baixo: {len(low)}",
            ]
            + [f"  {p['name']} ({p['sku']}): saldo {p['stock_milli'] / 1000:g} {p['unit']}" for p in low[:10]],
        )


ENTITY_CHOICES = (
    ("Outro", "other"),
    ("Cliente/Fornecedor", "party"),
    ("Contrato", "contract"),
    ("Venda", "sale"),
    ("Compra", "purchase"),
    ("Projeto", "project"),
    ("Produto", "product"),
)


class DocumentsScreen(BaseScreen):
    """Gestão documental local: anexa arquivos, pesquisa, exporta e exclui."""

    def __init__(self, app, **kw):
        super().__init__(app, "Documentos e anexos", **kw)
        self.selected = None
        self.choice_labels = [label for label, _code in ENTITY_CHOICES]
        self.type_spin = selector(text=self.choice_labels[0], values=self.choice_labels)
        self.entity_inp = text_input("ID da entidade (ex.: id do cliente)")
        self.title_inp = text_input("Título do documento")
        self.path_inp = text_input("Caminho do arquivo no computador…")
        self.notes_inp = text_input("Observações (opcional)")
        form = Card()
        form.add_widget(FieldRow("Vincular a:", self.type_spin))
        form.add_widget(FieldRow("ID da entidade:", self.entity_inp))
        form.add_widget(FieldRow("Título:", self.title_inp))
        form.add_widget(FieldRow("Arquivo:", self.path_inp))
        form.add_widget(FieldRow("Observações:", self.notes_inp))
        self.add(form)
        self.add(ButtonRow(action_button("Anexar arquivo", lambda *_: self._attach(), primary=True)))
        self.search_inp = text_input("Pesquisar por título, arquivo ou observação…")
        self.search_inp.bind(on_text_validate=lambda *_: self.refresh())
        self.add(self.search_inp)
        self.add(
            ButtonRow(
                action_button("Pesquisar", lambda *_: self.refresh()),
                action_button("Exportar selecionado", lambda *_: self._export()),
                action_button("Excluir selecionado", lambda *_: self._confirm_delete()),
            )
        )
        self.msg = message_label()
        self.add(self.msg)
        self.list_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.add(self.list_box)
        self.refresh()

    def on_show(self):
        self.refresh()

    def _entity_code(self) -> str:
        for label, code in ENTITY_CHOICES:
            if label == self.type_spin.text:
                return code
        return "other"

    def _attach(self):
        try:
            doc_id = self.app.services.documents.add_document_from_file(
                self._entity_code(),
                self.entity_inp.text.strip(),
                Path(self.path_inp.text.strip()),
                title=self.title_inp.text.strip(),
                notes=self.notes_inp.text.strip(),
            )
            self.msg.text = f"Documento anexado com sucesso ({doc_id[:8]}…)."
            self.title_inp.text = ""
            self.path_inp.text = ""
            self.notes_inp.text = ""
            self.refresh()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def refresh(self):
        self.list_box.clear_widgets()
        docs = self.app.services.documents.list_documents(search=self.search_inp.text.strip())
        if not docs:
            self.list_box.add_widget(
                wrap_label("Nenhum documento encontrado. Anexe um arquivo ou ajuste a pesquisa.", size=sp(13), color=CURRENT["muted"])
            )
            return
        self.list_box.add_widget(wrap_label(f"{len(docs)} documento(s) — clique para selecionar:", size=sp(13), color=CURRENT["muted"]))
        for doc in docs:
            size_kb = doc["size_bytes"] / 1024
            text = f"{doc['title']} · {doc['filename']} · {size_kb:.1f} KB · {enum_label('document_entity', doc['entity_type'])}"
            if doc["entity_id"]:
                text += f" ({doc['entity_id'][:8]}…)"
            if self.selected == doc["id"]:
                text = f"✓ {text}"
            self.list_box.add_widget(action_button(text, partial(lambda *_x, d=doc: self._select(d))))

    def _select(self, doc):
        self.selected = doc["id"]
        self.msg.text = f"Selecionado: {doc['title']} ({doc['filename']})"
        self.refresh()

    def _export(self):
        if not self.selected:
            self.msg.text = "Selecione um documento primeiro."
            return
        try:
            dest = Path(self.app.default_export_dir) / "documents"
            path = self.app.services.documents.export_document(self.selected, dest)
            self.msg.text = f"Exportado: {path}"
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _confirm_delete(self):
        if not self.selected:
            self.msg.text = "Selecione um documento primeiro."
            return
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        box.add_widget(wrap_label("Excluir este documento definitivamente?", size=sp(14)))
        popup = Popup(
            title="Confirmar exclusão",
            content=box,
            size_hint=(0.8, 0.4),
            background_color=CURRENT["surface"],
            title_color=CURRENT["text"],
            separator_color=PRIMARY,
        )
        box.add_widget(
            ButtonRow(
                action_button("Cancelar", lambda *_: popup.dismiss()),
                action_button("Excluir", lambda *_: (self._delete(), popup.dismiss()), primary=True),
            )
        )
        popup.open()

    def _delete(self):
        try:
            self.app.services.documents.delete_document(self.selected)
            self.selected = None
            self.msg.text = "Documento excluído."
            self.refresh()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
