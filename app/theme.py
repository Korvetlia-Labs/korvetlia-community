# SPDX-License-Identifier: MIT
"""Tema Verde Esmeralda Metálico + neutros (claro/escuro), WCAG 2.2 AA alvo.

O dicionário CURRENT guarda a paleta resolvida no momento. A troca de tema
reconstrói a árvore de widgets (app.apply_theme), então widgets nunca ficam
com cores antigas.
"""

PRIMARY = (0x00 / 255, 0x8F / 255, 0x65 / 255, 1)  # #008F65 (marca)
PRIMARY_FILL = (0x00 / 255, 0x7A / 255, 0x56 / 255, 1)  # #007A56 (botão: 5,36:1 com branco)
PRIMARY_DARK = (0x00 / 255, 0x5A / 255, 0x40 / 255, 1)
ACCENT = (0x20 / 255, 0xC9 / 255, 0x97 / 255, 1)  # #20C997
MINT = (0xA5 / 255, 0xE6 / 255, 0xC9 / 255, 1)  # #A5E6C9
DANGER = (0.78, 0.22, 0.17, 1)
ON_PRIMARY = (1, 1, 1, 1)

THEMES = {
    "light": {
        "bg": (0.965, 0.976, 0.968, 1),
        "surface": (1, 1, 1, 1),
        "surface_alt": (0.90, 0.93, 0.91, 1),
        "text": (0.08, 0.10, 0.09, 1),
        "muted": (0.35, 0.40, 0.38, 1),
        "line": (0.82, 0.87, 0.84, 1),
        "primary_text": (0.00, 0.43, 0.31, 1),  # #006E4E: 6,3:1 sobre branco
        "primary_fill": PRIMARY_FILL,
        "on_primary": (1, 1, 1, 1),
    },
    "dark": {
        "bg": (0.06, 0.08, 0.07, 1),
        "surface": (0.12, 0.15, 0.13, 1),
        "surface_alt": (0.18, 0.22, 0.20, 1),
        "text": (0.93, 0.96, 0.94, 1),
        "muted": (0.68, 0.74, 0.70, 1),
        "line": (0.25, 0.30, 0.27, 1),
        "primary_text": ACCENT,  # #20C997: alto contraste no tema escuro
        "primary_fill": PRIMARY_FILL,
        "on_primary": (1, 1, 1, 1),
    },
}

# Paleta vigente (mutável de propósito: helpers de UI a leem na criação).
CURRENT: dict[str, tuple] = dict(THEMES["light"])


def resolve(name: str, system_dark: bool = False) -> str:
    if name == "auto":
        return "dark" if system_dark else "light"
    return name if name in THEMES else "light"


def set_current_theme(name: str) -> str:
    resolved = resolve(name)
    CURRENT.clear()
    CURRENT.update(THEMES[resolved])
    return resolved
