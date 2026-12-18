# SPDX-License-Identifier: MIT
"""Tela de exportação universal: conjunto de dados × formato × destino."""

from __future__ import annotations

from pathlib import Path

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup

from app.screens import BaseScreen
from app.theme import CURRENT, PRIMARY
from app.ui import BodyScroll, ButtonRow, FieldRow, action_button, message_label, selector, text_input, wrap_label
from core.exports import FORMATS, LABELS, available_datasets, build_dataset, export_dataset


class ExportScreen(BaseScreen):
    def __init__(self, app, **kw):
        super().__init__(app, "Exportar dados (ODS, XLSX, CSV, PDF, Markdown, JSON)", **kw)
        self.names = available_datasets()
        labels = [f"{LABELS[n]} ({n})" for n in self.names]
        self.dataset_spin = selector(text=labels[0], values=labels)
        self.format_spin = selector(text="todos", values=["todos", *FORMATS])
        self.dest_inp = text_input(str(app.default_export_dir))
        self.add(FieldRow("Conjunto:", self.dataset_spin))
        self.add(FieldRow("Formato:", self.format_spin))
        self.add(FieldRow("Destino:", self.dest_inp))
        self.add(
            ButtonRow(
                action_button("Pré-visualizar", lambda *_: self._preview()),
                action_button("Exportar", lambda *_: self._export(), primary=True),
            )
        )
        self.msg = message_label()
        self.add(self.msg)
        self.add(
            wrap_label(
                "Formatos: ODS e XLSX (planilhas), CSV e JSON (intercâmbio), Markdown e PDF (relatórios legíveis). "
                "Para exportar templates/kits como .md completos, use a Biblioteca → Exportar TODOS os .md.",
                size=sp(12),
                color=CURRENT["muted"],
            )
        )

    def _name(self) -> str:
        return self.names[self.dataset_spin.values.index(self.dataset_spin.text)]

    def _dataset(self):
        return build_dataset(self._name(), self.app.services)

    def _preview(self):
        try:
            ds = self._dataset()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
            return
        lines = [ds.title, f"{len(ds.rows)} registro(s) · colunas: {', '.join(ds.columns) or '(vazio)'}", ""]
        for row in ds.rows[:20]:
            lines.append(" · ".join(ds.display(v, c) for v, c in zip(row, ds.columns)))
        if len(ds.rows) > 20:
            lines.append(f"… e mais {len(ds.rows) - 20} registro(s)")
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        scroll = BodyScroll()
        scroll.body.add_widget(wrap_label("\n".join(lines), size=sp(13)))
        box.add_widget(scroll)
        popup = Popup(
            title=f"Prévia: {ds.title}",
            content=box,
            size_hint=(0.94, 0.9),
            background_color=CURRENT["surface"],
            title_color=CURRENT["text"],
            separator_color=PRIMARY,
        )
        box.add_widget(ButtonRow(action_button("Fechar", lambda *_: popup.dismiss(), primary=True)))
        popup.open()

    def _export(self):
        try:
            ds = self._dataset()
            formats = list(FORMATS) if self.format_spin.text == "todos" else [self.format_spin.text]
            dest = Path(self.dest_inp.text.strip() or self.app.default_export_dir)
            paths = export_dataset(ds, dest, formats)
            self.msg.text = f"Exportado: {dest} ({', '.join(p.name for p in paths.values())})"
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
