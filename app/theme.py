# SPDX-License-Identifier: MIT
"""Tema Verde Esmeralda Metálico + neutros (claro/escuro), WCAG 2.2 AA alvo."""

PRIMARY = (0x00 / 255, 0x8F / 255, 0x65 / 255, 1)  # #008F65
ACCENT = (0x20 / 255, 0xC9 / 255, 0x97 / 255, 1)  # #20C997
MINT = (0xA5 / 255, 0xE6 / 255, 0xC9 / 255, 1)  # #A5E6C9

THEMES = {
    "light": {
        "bg": (0.97, 0.98, 0.97, 1),
        "surface": (1, 1, 1, 1),
        "text": (0.08, 0.10, 0.09, 1),
        "muted": (0.35, 0.40, 0.38, 1),
        "line": (0.82, 0.87, 0.84, 1),
    },
    "dark": {
        "bg": (0.06, 0.08, 0.07, 1),
        "surface": (0.12, 0.15, 0.13, 1),
        "text": (0.93, 0.96, 0.94, 1),
        "muted": (0.68, 0.74, 0.70, 1),
        "line": (0.25, 0.30, 0.27, 1),
    },
}


def resolve(name: str, system_dark: bool = False) -> str:
    if name == "auto":
        return "dark" if system_dark else "light"
    return name if name in THEMES else "light"


# Cor de texto vigente (o App atualiza em build/apply_theme). List mutável p/ helpers sem app.
CURRENT_TEXT = [(0.08, 0.10, 0.09, 1)]


def set_current_theme(name: str) -> str:
    resolved = resolve(name)
    CURRENT_TEXT[0] = THEMES[resolved]["text"]
    return resolved
