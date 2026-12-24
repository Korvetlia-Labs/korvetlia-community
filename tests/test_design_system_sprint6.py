# SPDX-License-Identifier: MIT
"""Sprint 6 — tokens de design, contraste WCAG e consistência global de componentes."""

from __future__ import annotations

from app.theme import CHART, SEMANTIC, SPACE, THEMES, TYPE


def _luminance(rgb):
    def channel(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(float(c)) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(fg, bg):
    l1, l2 = _luminance(fg), _luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def test_theme_tokens_and_wcag_contrast():
    assert SPACE["xs"] < SPACE["sm"] < SPACE["md"] < SPACE["lg"] < SPACE["xl"]
    assert TYPE["caption"] < TYPE["body"] < TYPE["title"] < TYPE["display"]
    assert set(CHART) == {"positive", "negative", "neutral"}
    for name in ("light", "dark"):
        theme = THEMES[name]
        assert _contrast(theme["text"], theme["surface"]) >= 4.5, name
        assert _contrast(theme["text"], theme["bg"]) >= 4.5, name
        assert _contrast(theme["primary_text"], theme["surface"]) >= 4.5, name
        assert _contrast(theme["on_primary"], theme["primary_fill"]) >= 4.5, name
        assert _contrast(theme["muted"], theme["surface"]) >= 3.0, name
        for tone in ("success", "warning", "danger", "info"):
            assert _contrast(theme[f"{tone}_fg"], theme[f"{tone}_bg"]) >= 4.5, (name, tone)
        assert set(SEMANTIC[name]) <= set(theme)


def test_global_components_use_design_tokens():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    ui_src = (root / "app" / "ui.py").read_text(encoding="utf-8")
    screens_src = (root / "app" / "screens.py").read_text(encoding="utf-8")
    assert "SPACE" in ui_src and "TYPE" in ui_src
    assert "Divider()" in screens_src and "self.header" in screens_src
    assert 'CURRENT["danger_fg"]' in screens_src
    # novas telas usam os componentes do design system
    for name in ("supply_screens.py", "commercial_screens.py", "finance_advanced_screen.py", "admin_screens.py"):
        src = (root / "app" / name).read_text(encoding="utf-8")
        assert "SectionHeader" in src and "Card" in src and "message_label" in src, name
