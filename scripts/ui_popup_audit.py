# SPDX-License-Identifier: MIT
"""Auditoria real de layout dos diálogos (popups) em vários tamanhos de tela.

Abre biblioteca (prévia oficial e editor de cópia), prévia de exportação e menu de
navegação; verifica corte de texto, filhos fora do pai (exceto ScrollView), dimensões
inválidas e botões fora da área do popup. Requer display X11/Wayland.

Uso: python scripts/ui_popup_audit.py
Sai com código 1 se encontrar violações.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="korvetlia-popup-audit-"))
os.environ["KORVETLIA_DB"] = str(TMP / "audit.db")

from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.uix.button import Button  # noqa: E402
from kivy.uix.popup import Popup  # noqa: E402
from kivy.uix.scrollview import ScrollView  # noqa: E402
from kivy.uix.textinput import TextInput  # noqa: E402

from app.main import KorvetliaApp  # noqa: E402

SIZES = [(360, 640), (640, 480), (768, 1024), (1366, 768), (1920, 1080)]
TOL = 3
problems: list[str] = []


def walk(widget, path=""):
    if getattr(widget, "opacity", 1) <= 0.01:
        return
    if widget.width <= 0 or widget.height <= 0:
        problems.append(f"{path}/{type(widget).__name__}: dimensão inválida {widget.size}")
        return
    here = f"{path}/{type(widget).__name__}"
    text = getattr(widget, "text", "")
    if isinstance(text, str) and text.strip() and not isinstance(widget, TextInput):
        tw, th = widget.texture_size
        if tw > widget.width + TOL:
            problems.append(f"{here}: texto largo {tw:.0f} > {widget.width:.0f} ({text[:40]!r})")
        if th > widget.height + TOL:
            problems.append(f"{here}: texto alto {th:.0f} > {widget.height:.0f} ({text[:40]!r})")
    for child in widget.children:
        if not isinstance(widget, ScrollView):
            if child.x < widget.x - 1 or child.y < widget.y - 1:
                problems.append(f"{here}: filho {type(child).__name__} fora (baixo/esquerda)")
            if child.right > widget.right + 1:
                problems.append(f"{here}: filho {type(child).__name__} estoura à direita")
        walk(child, here)


def open_popup():
    pops = [w for w in Window.children if isinstance(w, Popup) and getattr(w, "_is_open", False)]
    return pops[-1] if pops else None


def close_popups():
    for pop in [w for w in Window.children if isinstance(w, Popup)]:
        pop.dismiss(animation=False)


class AuditApp(KorvetliaApp):
    def build(self):
        root = super().build()
        if os.environ.get("KORVETLIA_THEME"):
            self.apply_theme(os.environ["KORVETLIA_THEME"])
        self.size_idx = 0
        Clock.schedule_once(self._next_size, 0.6)
        return root

    def _next_size(self, *_a):
        if self.size_idx >= len(SIZES):
            print(f"\n== {len(problems)} problema(s) ==")
            for p in problems[:80]:
                print(" -", p)
            self.stop()
            return
        self.width, self.height = SIZES[self.size_idx]
        self.size_idx += 1
        if self.width < 640:
            Window.minimum_width = 0
        if self.height < 480:
            Window.minimum_height = 0
        Window.size = (self.width, self.height)
        Clock.schedule_once(lambda dt: self._audit_size(), 0.4)

    def _audit_size(self):
        self.root.shell.show("templates")
        self.root.do_layout()
        screen = self.root.shell.screens["templates"]
        tag = f"{self.width}x{self.height}"

        def check_popup(name):
            pop = open_popup()
            if pop is None:
                problems.append(f"{name}@{tag}: popup não abriu")
                return
            self.root.do_layout()
            before = len(problems)
            # conteúdo e botões precisam caber na janela
            if pop.x < -1 or pop.y < -1 or pop.right > Window.width + 1 or pop.top > Window.height + 1:
                problems.append(f"{name}@{tag}: popup fora da janela {pop.pos} {pop.size} janela {Window.size}")
            content = pop.content
            walk(content, f"{name}@{tag}")
            for w in _visible_buttons(content):
                if w.right > content.right + TOL or w.x < content.x - TOL:
                    problems.append(f"{name}@{tag}: botão {w.text!r} fora do popup")
                if w.top > content.top + TOL or w.y < content.y - TOL:
                    problems.append(f"{name}@{tag}: botão {w.text!r} fora vertical do popup")
            print(f"[{tag}] {name}: {len(problems) - before} problema(s)")

        # 1) prévia oficial do maior template
        items = self.services.library.list_items("templates")
        item = max(items, key=lambda it: len(self.services.library.get_content("templates", it["id"])))
        screen._open_official(item)
        Clock.schedule_once(lambda dt: self._after_open("prévia oficial", check_popup, 1), 0.3)

    def _after_open(self, name, checker, phase):
        checker(name)
        close_popups()
        if phase == 1:
            screen = self.root.shell.screens["templates"]
            uid = self.services.library.use_item("templates", "tpl-dre-simplificado")
            self._uid = uid
            screen.refresh()
            screen._edit_user(self.services.library.get_user_template(uid))
            Clock.schedule_once(lambda dt: self._after_open("editor de cópia", checker, 2), 0.3)
        elif phase == 2:
            self.root.shell.show("export")
            exp = self.root.shell.screens["export"]
            exp._preview()
            Clock.schedule_once(lambda dt: self._after_open("prévia exportação", checker, 3), 0.3)
        elif phase == 3:
            if self.width < 680:
                self.root.shell.show("dashboard")
                self.root.shell._open_nav_popup()
                Clock.schedule_once(lambda dt: self._after_open("menu navegação", checker, 4), 0.3)
            else:
                Clock.schedule_once(self._finish_size, 0.1)
        else:
            Clock.schedule_once(self._finish_size, 0.1)

    def _finish_size(self, *_a):
        close_popups()
        Clock.schedule_once(self._next_size, 0.2)


def _visible_buttons(widget, in_scroll=False):
    """Botões fora de ScrollView (os de dentro rolam de propósito)."""
    in_scroll = in_scroll or isinstance(widget, ScrollView)
    for c in widget.children:
        if isinstance(c, Button) and not in_scroll:
            yield c
        yield from _visible_buttons(c, in_scroll or isinstance(c, ScrollView))


if __name__ == "__main__":
    AuditApp().run()
    raise SystemExit(1 if problems else 0)
