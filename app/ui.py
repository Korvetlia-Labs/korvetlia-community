# SPDX-License-Identifier: MIT
"""Componentes de interface responsivos do Korvetlia Community.

Regras:
- nada de alturas fixas que cortem texto: labels e botões calculam a altura
  a partir do texto quebrado na largura real;
- telas crescem/encolhem com a janela (size_hint), com mínimo utilizável;
- em larguras estreitas, linhas de botões viram colunas;
- todas as medidas em dp/sp (respeitam a densidade do dispositivo).
"""

from __future__ import annotations

from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from app.theme import CURRENT, DANGER, PRIMARY, SPACE, TYPE
from core.paths import data_path

# Limiares de largura (dp) usados pelo shell e pelos componentes.
NARROW = dp(680)  # abaixo disso a barra lateral some (menu popup)
MEDIUM = dp(900)
WIDE = dp(1200)

PAD = dp(12)
GAP = dp(8)


def wrap_label(text: str = "", bold: bool = False, size: int | float | None = None, color=None, **kw) -> Label:
    """Label com quebra de linha e altura automática (nunca corta o texto)."""

    lab = Label(
        text=text,
        bold=bold,
        font_size=size if size is not None else sp(14),
        color=color if color is not None else CURRENT["text"],
        halign="left",
        valign="top",
        size_hint_y=None,
        **kw,
    )

    def _sync(*_a):
        width = max(lab.width - dp(4), dp(40))
        if lab.text_size != (width, None):
            lab.text_size = (width, None)
        lab.height = max(lab.texture_size[1] + dp(2), dp(18))

    lab.bind(width=_sync, texture_size=_sync)
    _sync()
    return lab


class MessageLabel(Label):
    """Mensagem de status: verde para sucesso, vermelha quando começa com erro."""

    ERROR_PREFIXES = ("erro", "falhou", "inválid", "inval", "não foi", "nao foi")

    def on_text(self, *_a):
        low = (self.text or "").strip().lower()
        self.color = DANGER if low.startswith(self.ERROR_PREFIXES) else CURRENT["primary_text"]


class ResponsiveButton(Button):
    """Botão com texto quebrado, altura automática e estado primário/secundário."""

    def __init__(self, text: str = "", on_press=None, primary: bool = False, compact: bool = False, danger: bool = False, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("halign", "center")
        kw.setdefault("valign", "middle")
        kw.setdefault("font_size", sp(13) if compact else sp(14))
        kw.setdefault("padding", (dp(10), dp(6)))
        kw.setdefault("bold", bool(primary))
        super().__init__(text=text, **kw)
        self.primary = primary
        self.background_normal = ""
        self.background_down = ""
        if danger:
            self.background_color = (0.78, 0.22, 0.17, 1)
            self.color = CURRENT["on_primary"]
        elif primary:
            self.background_color = CURRENT["primary_fill"]
            self.color = CURRENT["on_primary"]
        else:
            self.background_color = CURRENT["surface_alt"]
            self.color = CURRENT["text"]
        self.bind(width=self._sync, texture_size=self._sync)
        if on_press is not None:
            self.bind(on_press=on_press)
        self._sync()

    def _sync(self, *_a):
        width = max(self.width - dp(16), dp(40))
        if self.text_size != (width, None):
            self.text_size = (width, None)
        self.height = max(self.texture_size[1] + dp(14), dp(40))


def message_label(text: str = "", **kw) -> MessageLabel:
    """Label de mensagens com altura automática e cor semântica."""
    kw.setdefault("size_hint_y", None)
    kw.setdefault("halign", "left")
    kw.setdefault("valign", "top")
    kw.setdefault("font_size", sp(13))
    lab = MessageLabel(text=text, **kw)
    lab.bind(width=lambda i, w: setattr(i, "text_size", (max(w - dp(4), dp(40)), None)))
    lab.bind(texture_size=lambda i, ts: setattr(i, "height", max(ts[1] + dp(2), dp(18))))
    return lab


def action_button(text: str = "", on_press=None, primary: bool = False, **kw) -> ResponsiveButton:
    return ResponsiveButton(text=text, on_press=on_press, primary=primary, **kw)


def selector(**kw) -> Spinner:
    """Spinner de altura fixa que elide textos longos em vez de estourar a largura."""
    kw.setdefault("size_hint_y", None)
    kw.setdefault("height", dp(40))
    kw.setdefault("background_normal", "")
    kw.setdefault("background_color", CURRENT["surface_alt"])
    kw.setdefault("color", CURRENT["text"])
    kw.setdefault("font_size", sp(TYPE["body"]))
    spin = Spinner(**kw)
    spin.shorten = True
    spin.shorten_from = "right"
    spin.bind(width=lambda i, w: setattr(i, "text_size", (max(w - dp(16), dp(30)), None)))
    return spin


def text_input(hint: str = "", password: bool = False, **kw) -> TextInput:
    kw.setdefault("size_hint_y", None)
    kw.setdefault("height", dp(40))
    kw.setdefault("multiline", False)
    kw.setdefault("font_size", sp(TYPE["body"]))
    kw.setdefault("padding", [dp(8), dp(8), dp(8), dp(8)])
    inp = TextInput(hint_text=hint, password=password, **kw)
    inp.background_normal = ""
    inp.background_active = ""
    inp.background_color = CURRENT["surface"]
    inp.foreground_color = CURRENT["text"]
    inp.hint_text_color = CURRENT["muted"]
    inp.cursor_color = CURRENT["focus"]
    inp.selection_color = PRIMARY[:3] + (0.35,)
    return inp


class FieldRow(BoxLayout):
    """Rótulo + campo na mesma linha; o rótulo quebra em larguras estreitas."""

    def __init__(self, label: str, widget, label_share: float = 0.30, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, spacing=dp(6), **kw)
        self.lab = Label(
            text=label,
            size_hint_x=label_share,
            halign="left",
            valign="middle",
            font_size=sp(13),
            color=CURRENT["text"],
        )
        self.lab.bind(size=lambda inst, s: setattr(inst, "text_size", (max(s[0] - dp(2), dp(20)), None)))

        def _sync_height(*_a):
            self.height = max(widget.height, self.lab.texture_size[1] + dp(6), dp(38))

        self.lab.bind(texture_size=_sync_height)
        widget.bind(height=_sync_height)
        self.add_widget(self.lab)
        self.add_widget(widget)
        _sync_height()


class ButtonRow(BoxLayout):
    """Fila de botões que vira coluna quando a largura é insuficiente."""

    def __init__(self, *buttons: Button, **kw):
        super().__init__(size_hint_y=None, spacing=dp(6), **kw)
        self._buttons = list(buttons)
        for b in buttons:
            b.size_hint_x = 1
            self.add_widget(b)
            b.bind(height=self._sync_height)
        self.bind(width=self._apply)
        self._apply()

    def _apply(self, *_a):
        narrow = self.width < dp(560)
        self.orientation = "vertical" if narrow else "horizontal"
        self._sync_height()

    def _sync_height(self, *_a):
        if not self._buttons:
            self.height = 0
            return
        if self.orientation == "horizontal":
            self.height = max(b.height for b in self._buttons)
        else:
            self.height = sum(b.height for b in self._buttons) + self.spacing * (len(self._buttons) - 1)


class Card(BoxLayout):
    """Bloco visual com superfície e borda do tema, usado para agrupar conteúdo."""

    def __init__(self, **kw):
        kw.setdefault("orientation", "vertical")
        kw.setdefault("size_hint_y", None)
        kw.setdefault("spacing", dp(SPACE["sm"]))
        kw.setdefault("padding", dp(SPACE["md"]))
        super().__init__(**kw)
        with self.canvas.before:
            Color(*CURRENT["surface"])
            self._bg = Rectangle(pos=self.pos, size=self.size)
            Color(*CURRENT["line"])
            self._border = Line(rectangle=(self.x, self.y, self.width, self.height), width=1)
        self.bind(pos=self._sync_canvas, size=self._sync_canvas)
        self.bind(minimum_height=self.setter("height"))

    def _sync_canvas(self, *_a):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._border.rectangle = (self.x, self.y, self.width, self.height)


def section(text: str) -> Label:
    return wrap_label(text, bold=True, size=sp(15), color=CURRENT["primary_text"])


class TopBoxLayout(BoxLayout):
    """BoxLayout vertical que empilha os filhos a partir do TOPO.

    O BoxLayout padrão empilha a partir da base; quando o conteúdo é menor que
    a área visível, sobra um espaço vazio no topo (o conteúdo "afunda").
    Aqui o primeiro widget adicionado fica no topo e filhos com size_hint_y
    preenchido dividem o espaço restante.
    """

    def do_layout(self, *largs):
        children = self.children
        pl, pt, pr, pb = self.padding
        if not children:
            self.minimum_size = (pl + pr, pt + pb)
            return
        spacing = self.spacing
        avail_w = max(0.0, self.width - pl - pr)
        fixed_content = sum(c.height for c in children if c.size_hint_y is None)
        min_w = max([c.width for c in children if c.size_hint_x is None] + [0]) + pl + pr
        min_h = fixed_content + spacing * (len(children) - 1) + pt + pb
        self.minimum_size = (min_w, min_h)
        fixed = fixed_content + spacing * (len(children) - 1)
        stretch = [c for c in children if c.size_hint_y is not None]
        stretch_sum = sum(c.size_hint_y for c in stretch) or 1.0
        extra = max(0.0, self.height - pt - pb - fixed)
        y = self.y + self.height - pt
        for child in reversed(children):
            if child.size_hint_y is None:
                h = child.height
            else:
                h = extra * child.size_hint_y / stretch_sum
            if child.size_hint_x is None:
                w = child.width
            else:
                w = avail_w * child.size_hint_x
            child.size = (w, h)
            y -= h
            child.pos = (self.x + pl, y)
            y -= spacing


class BodyScroll(ScrollView):
    """Área de rolagem vertical única da tela (evita ScrollView aninhado).

    O conteúdo ocupa no mínimo a altura visível e fica alinhado ao TOPO em
    telas curtas (em vez de "flutuar" no rodapé, comportamento padrão do
    ScrollView combinado com o empilhamento de baixo para cima do BoxLayout).
    """

    def __init__(self, **kw):
        kw.setdefault("size_hint", (1, 1))
        kw.setdefault("bar_width", dp(8))
        super().__init__(**kw)
        self.body = TopBoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        self.add_widget(self.body)
        self.body.bind(minimum_height=self._sync_height)
        self.bind(height=self._sync_height)

    def _sync_height(self, *_a):
        self.body.height = max(self.body.minimum_height, self.height)


class SectionHeader(BoxLayout):
    """Cabeçalho de seção: título com hierarquia e subtítulo opcional."""

    def __init__(self, title: str, subtitle: str = "", **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(2), **kw)
        self.title_lab = wrap_label(title, bold=True, size=sp(TYPE["subtitle"]), color=CURRENT["primary_text"])
        self.add_widget(self.title_lab)
        self.subtitle_lab = None
        if subtitle:
            self.subtitle_lab = wrap_label(subtitle, size=sp(TYPE["small"]), color=CURRENT["muted"])
            self.add_widget(self.subtitle_lab)
        self.bind(minimum_height=self.setter("height"))


class KpiCard(Card):
    """Cartão de indicador: rótulo, valor em destaque e dica/contexto opcional."""

    def __init__(self, label: str, value: str = "—", hint: str = "", **kw):
        kw.setdefault("size_hint_x", 1)
        kw.setdefault("padding", dp(SPACE["md"]))
        kw.setdefault("spacing", dp(2))
        super().__init__(**kw)
        self.label_lab = wrap_label(label.upper(), size=sp(TYPE["caption"]), color=CURRENT["muted"])
        self.value_lab = wrap_label(value, bold=True, size=sp(TYPE["title"]), color=CURRENT["text"])
        self.hint_lab = wrap_label(hint, size=sp(TYPE["small"]), color=CURRENT["muted"]) if hint else None
        self.add_widget(self.label_lab)
        self.add_widget(self.value_lab)
        if self.hint_lab is not None:
            self.add_widget(self.hint_lab)

    def set_value(self, value: str, hint: str | None = None) -> None:
        self.value_lab.text = value
        if hint is not None and self.hint_lab is not None:
            self.hint_lab.text = hint


class Badge(Label):
    """Etiqueta curta com cor semântica (tons: neutral, success, warning, danger, info)."""

    def __init__(self, text: str = "", tone: str = "neutral", **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("bold", True)
        kw.setdefault("font_size", sp(TYPE["caption"]))
        kw.setdefault("padding", (dp(8), dp(3)))
        super().__init__(text=text, **kw)
        self.tone = tone
        bg, fg = self._colors()
        self.color = fg
        with self.canvas.before:
            Color(*bg)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda *_a: setattr(self._bg, "pos", self.pos))
        self.bind(size=self._sync_size)
        self.bind(texture_size=self._sync_size)
        self._sync_size()

    def _colors(self):
        if self.tone in ("success", "warning", "danger", "info"):
            return CURRENT[f"{self.tone}_bg"], CURRENT[f"{self.tone}_fg"]
        return CURRENT["surface_alt"], CURRENT["text"]

    def _sync_size(self, *_a):
        ts = self.texture_size
        self.width = max(ts[0] + dp(16), dp(28))
        self.height = max(ts[1] + dp(8), dp(22))
        self._bg.size = self.size


class Divider(Widget):
    """Linha divisória discreta com a cor de borda do tema."""

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(1))
        super().__init__(**kw)
        with self.canvas:
            Color(*CURRENT["line"])
            self._line = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_a):
        self._line.pos = self.pos
        self._line.size = self.size


class EmptyState(Card):
    """Estado vazio informativo, com título e orientação de próximo passo."""

    def __init__(self, title: str, hint: str = "", **kw):
        super().__init__(**kw)
        self.add_widget(wrap_label(title, bold=True, size=sp(TYPE["body"]), color=CURRENT["text"]))
        if hint:
            self.add_widget(wrap_label(hint, size=sp(TYPE["small"]), color=CURRENT["muted"]))


def brand_logo_path():
    """Caminho da logo oficial com tipografia (asset versionado)."""
    return data_path("assets", "brand", "optimized", "logo-com-tipografia.png")


class BrandLogo(AnchorLayout):
    """Logo oficial com tipografia, centralizada e proporcional (fallback textual se ausente)."""

    def __init__(self, height: float | None = None, **kw):
        logo_h = height or dp(96)
        super().__init__(anchor_x="center", anchor_y="center", size_hint_y=None, height=logo_h, **kw)
        path = brand_logo_path()
        self.available = path is not None
        if path is not None:
            self.image = Image(
                source=str(path),
                size_hint=(None, None),
                size=(logo_h, logo_h),
                allow_stretch=True,
                keep_ratio=True,
            )
            self.add_widget(self.image)
