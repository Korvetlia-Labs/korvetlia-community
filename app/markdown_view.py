# SPDX-License-Identifier: MIT
"""Renderiza o Markdown de templates/kits em widgets Kivy legíveis e responsivos."""

from __future__ import annotations

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from app.markdown_doc import parse_markdown
from app.theme import CURRENT
from app.ui import Card, wrap_label


def render_markdown(text: str) -> list[Widget]:
    """Converte o texto em uma lista de widgets (sem ScrollView: o chamador adiciona ao BodyScroll)."""
    widgets: list[Widget] = []
    for block in parse_markdown(text):
        kind = block["kind"]
        if kind == "heading":
            level = block["level"]
            if level == 1:
                widgets.append(wrap_label(block["text"], bold=True, size=sp(18), color=CURRENT["primary_text"]))
            elif level == 2:
                widgets.append(wrap_label(block["text"], bold=True, size=sp(15), color=CURRENT["primary_text"]))
            else:
                widgets.append(wrap_label(block["text"], bold=True, size=sp(14)))
        elif kind == "quote":
            widgets.append(wrap_label(block["text"], size=sp(12), color=CURRENT["muted"]))
        elif kind == "list":
            widgets.append(wrap_label(f"{block['marker']} {block['text']}", size=sp(13)))
        elif kind == "checkbox":
            box = "[x]" if block["checked"] else "[ ]"
            widgets.append(wrap_label(f"{box} {block['text']}", size=sp(13)))
        elif kind == "table":
            headers = block["headers"]
            rows = block["rows"]
            if not rows:
                if block.get("empty_rows") or headers:
                    widgets.append(
                        wrap_label(
                            "Preencha as colunas: " + " · ".join(h for h in headers if h),
                            size=sp(12),
                            color=CURRENT["muted"],
                        )
                    )
                continue
            for row in rows:
                card = Card()
                for header, value in zip(headers, row):
                    if value == "":
                        continue
                    card.add_widget(wrap_label(f"{header}: {value}" if header else value, size=sp(13)))
                widgets.append(card)
        elif kind == "rule":
            continue
        else:  # paragraph
            widgets.append(wrap_label(block["text"], size=sp(13)))
    return widgets


class MarkdownBody(BoxLayout):
    """Bloco vertical com altura automática contendo o Markdown renderizado."""

    def __init__(self, text: str = "", **kw):
        kw.setdefault("orientation", "vertical")
        kw.setdefault("spacing", dp(6))
        kw.setdefault("size_hint_y", None)
        super().__init__(**kw)
        self.bind(minimum_height=self.setter("height"))
        self.set_text(text)

    def set_text(self, text: str):
        self.clear_widgets()
        for widget in render_markdown(text):
            self.add_widget(widget)
