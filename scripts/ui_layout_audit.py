# SPDX-License-Identifier: MIT
"""Auditoria real de layout da interface (requer display X11/Wayland).

Abre o aplicativo, percorre TODAS as telas em vários tamanhos de janela e
verifica, widget a widget:
- texto não cortado na largura/altura (texture_size <= tamanho);
- filhos contidos no pai (fora de ScrollView, que rola de propósito);
- nenhum widget visível com dimensão <= 0.

Uso:
    python scripts/ui_layout_audit.py                 # tamanhos padrão
    python scripts/ui_layout_audit.py 1280x800 800x600

Sai com código 1 se encontrar violações. Não roda em CI headless (sem display).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

DB = Path(tempfile.mkdtemp(prefix="korvetlia-audit-")) / "audit.db"


def main() -> int:
    import os

    os.environ["KORVETLIA_DB"] = str(DB)

    from kivy.clock import Clock
    from kivy.core.window import Window
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.textinput import TextInput

    from app.main import NAV_IDS, KorvetliaApp

    sizes = [(1280, 800), (1024, 700), (900, 640), (800, 600), (700, 520), (640, 480)]
    if len(sys.argv) > 1:
        sizes = [tuple(int(x) for x in arg.split("x")) for arg in sys.argv[1:]]
    problems: list[str] = []
    tolerance = 3

    def walk(widget, path=""):
        if widget.opacity <= 0.01:
            return
        if widget.width <= 0 or widget.height <= 0:
            problems.append(f"{path}/{type(widget).__name__}: dimensão inválida {widget.size}")
            return
        here = f"{path}/{type(widget).__name__}"
        text = getattr(widget, "text", "")
        if isinstance(text, str) and text.strip() and not isinstance(widget, TextInput):
            tw, th = widget.texture_size
            if tw > widget.width + tolerance:
                problems.append(f"{here}: texto largo {tw:.0f} > {widget.width:.0f} ({text[:40]!r})")
            if th > widget.height + tolerance:
                problems.append(f"{here}: texto alto {th:.0f} > {widget.height:.0f} ({text[:40]!r})")
        for child in widget.children:
            if not isinstance(widget, ScrollView):
                if child.x < widget.x - 1 or child.y < widget.y - 1:
                    problems.append(f"{here}: filho {type(child).__name__} fora (baixo/esquerda)")
                if child.right > widget.right + 1:
                    problems.append(f"{here}: filho {type(child).__name__} estoura à direita")
            walk(child, here)

    class AuditApp(KorvetliaApp):
        def build(self):
            root = super().build()
            if os.environ.get("KORVETLIA_THEME"):
                self.apply_theme(os.environ["KORVETLIA_THEME"])
            self.combos = [(size, screen) for size in sizes for screen in NAV_IDS]
            Clock.schedule_once(self._next, 0.5)
            return root

        def _next(self, *_a):
            if not self.combos:
                print(f"\n== {len(problems)} problema(s) ==")
                for problem in problems[:80]:
                    print(" -", problem)
                self.stop()
                return
            (width, height), screen = self.combos.pop(0)
            # testa também tamanhos de telefone abaixo do mínimo de desktop
            if width < 640:
                Window.minimum_width = 0
            if height < 480:
                Window.minimum_height = 0
            Window.size = (width, height)
            self.root.shell.show(screen)
            Clock.schedule_once(lambda dt: self._check(width, height, screen), 0.35)

        def _check(self, width, height, screen):
            self.root.do_layout()
            before = len(problems)
            walk(self.root.shell.screen_area, f"{screen}@{width}x{height}")
            walk(self.root.shell.topbar, f"{screen}@{width}x{height}/topbar")
            if self.root.shell.sidebar.opacity > 0.01:
                walk(self.root.shell.sidebar, f"{screen}@{width}x{height}/sidebar")
            new = problems[before:]
            if new:
                print(f"[FALHA] {screen} {width}x{height}: {len(new)} problema(s)")
                for problem in new[:5]:
                    print("    ", problem)
            Clock.schedule_once(self._next, 0.05)

    AuditApp().run()
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
