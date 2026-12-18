# SPDX-License-Identifier: MIT
"""Testes do parser de Markdown usado na pré-visualização de templates/kits."""

from __future__ import annotations

from app.markdown_doc import parse_markdown


def test_headings_quotes_and_paragraphs():
    blocks = parse_markdown(
        "# Título\n\n> **Finalidade:** testar\n> **Licença:** MIT\n\nTexto simples com **negrito** e `código`.\n"
    )
    kinds = [b["kind"] for b in blocks]
    assert kinds == ["heading", "quote", "quote", "paragraph"]
    assert blocks[0] == {"kind": "heading", "level": 1, "text": "Título"}
    assert blocks[1] == {"kind": "quote", "text": "Finalidade: testar"}
    assert blocks[2] == {"kind": "quote", "text": "Licença: MIT"}
    assert blocks[3] == {"kind": "paragraph", "text": "Texto simples com negrito e código."}


def test_quote_lines_stay_separate_blocks():
    blocks = parse_markdown("> **Finalidade:** a\n> **Público:** b\n")
    assert [b["kind"] for b in blocks] == ["quote", "quote"]
    assert [b["text"] for b in blocks] == ["Finalidade: a", "Público: b"]


def test_lists_checkboxes_and_rules():
    blocks = parse_markdown("- item um\n- item dois\n\n1. primeiro\n2. segundo\n\n- [ ] fazer\n- [x] feito\n\n---\n")
    assert blocks == [
        {"kind": "list", "ordered": False, "marker": "•", "text": "item um"},
        {"kind": "list", "ordered": False, "marker": "•", "text": "item dois"},
        {"kind": "list", "ordered": True, "marker": "1.", "text": "primeiro"},
        {"kind": "list", "ordered": True, "marker": "2.", "text": "segundo"},
        {"kind": "checkbox", "checked": False, "text": "fazer"},
        {"kind": "checkbox", "checked": True, "text": "feito"},
        {"kind": "rule"},
    ]


def test_table_parsing_handles_escaped_pipes_and_alignment():
    md = (
        "| Item | Valor (R$) |\n"
        "|:---|---:|\n"
        "| Receita | 100,00 |\n"
        "| **Total** | **100,00** |\n"
        "\n"
        "Depois.\n"
    )
    blocks = parse_markdown(md)
    assert blocks[0] == {
        "kind": "table",
        "headers": ["Item", "Valor (R$)"],
        "rows": [["Receita", "100,00"], ["Total", "100,00"]],
        "empty_rows": 0,
    }
    assert blocks[1] == {"kind": "paragraph", "text": "Depois."}


def test_table_keeps_track_of_blank_rows_and_uneven_rows():
    md = "| A | B | C |\n|---|---|---|\n|  |  |  |\n| x |\n"
    table = parse_markdown(md)[0]
    assert table["kind"] == "table"
    assert table["headers"] == ["A", "B", "C"]
    assert table["empty_rows"] == 1
    assert table["rows"] == [["x", "", ""]]


def test_markdown_from_real_template_has_readable_blocks(env):
    text = env.library.get_content("templates", "tpl-dre-simplificado")
    blocks = parse_markdown(text)
    assert blocks[0]["kind"] == "heading" and blocks[0]["level"] == 1
    tables = [b for b in blocks if b["kind"] == "table"]
    assert len(tables) == 1 and tables[0]["headers"] == ["Linha", "Valor (R$)"]
    assert len(tables[0]["rows"]) == 6
    assert all(len(r) == 2 for r in tables[0]["rows"])


def test_table_cells_with_escaped_pipes():
    md = "| Item | Obs |\n|---|---|\n| a \\| b | c |\n| d | e \\| f |\n"
    table = parse_markdown(md)[0]
    assert table["headers"] == ["Item", "Obs"]
    assert table["rows"] == [["a | b", "c"], ["d", "e | f"]]
