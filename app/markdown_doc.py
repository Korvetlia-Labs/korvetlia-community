# SPDX-License-Identifier: MIT
"""Parser leve de Markdown (subconjunto usado por templates/kits), sem dependências.

Converte o texto em blocos estruturados para a interface montar a
pré-visualização com widgets legíveis (títulos, citações, listas, checkboxes
e tabelas como cartões campo/valor), em vez de exibir os símbolos `|`, `#` e
`**` crus na tela.
"""

from __future__ import annotations

import re

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_CODE = re.compile(r"`([^`]+)`")
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_QUOTE = re.compile(r"^>\s?(.*)$")
_CHECKBOX = re.compile(r"^[-*+]\s+\[([ xX])\]\s+(.*)$")
_ORDERED = re.compile(r"^(\d+)[.)]\s+(.*)$")
_UNORDERED = re.compile(r"^[-*+]\s+(.*)$")
_SEP_CELL = re.compile(r"^:?-{2,}:?$")
_RULE = re.compile(r"^(?:-{3,}|\*{3,}|_{3,})$")


def clean_inline(text: str) -> str:
    """Remove marcação inline (**negrito** e `código`) mantendo o texto."""
    text = _BOLD.sub(r"\1", text.strip())
    text = _CODE.sub(r"\1", text)
    return text.strip()


def _split_row(row: str) -> list[str]:
    r"""Divide por `|` não escapado; `\|` vira pipe literal (semântica CommonMark)."""
    stripped = row.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith("\\|"):
        stripped = stripped[:-1]
    cells: list[str] = []
    current: list[str] = []
    escaped = False
    for ch in stripped:
        if escaped:
            current.append("|" if ch == "|" else ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == "|":
            cells.append("".join(current))
            current = []
        else:
            current.append(ch)
    if escaped:
        current.append("\\")
    cells.append("".join(current))
    return cells


def _cells(row: str) -> list[str]:
    return [clean_inline(c) for c in _split_row(row)]


def _is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(_SEP_CELL.match(c) for c in cells)


def parse_markdown(text: str) -> list[dict]:
    """Converte Markdown em uma lista de blocos (dicts) prontos para renderização."""
    lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: list[dict] = []
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        line = raw.strip()
        if not line:
            i += 1
            continue

        # Tabela: linhas consecutivas iniciadas por "|"
        if line.startswith("|"):
            table_lines = []
            while i < n and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            headers = _cells(table_lines[0])
            body_lines = table_lines[1:]
            if body_lines and _is_separator(_cells(body_lines[0])):
                body_lines = body_lines[1:]
            rows: list[list[str]] = []
            empty_rows = 0
            for body in body_lines:
                cells = _cells(body)
                if all(c == "" for c in cells):
                    empty_rows += 1
                    continue
                if len(cells) < len(headers):
                    cells = cells + [""] * (len(headers) - len(cells))
                elif len(cells) > len(headers):
                    cells = cells[: len(headers)]
                rows.append(cells)
            blocks.append({"kind": "table", "headers": headers, "rows": rows, "empty_rows": empty_rows})
            continue

        m = _HEADING.match(line)
        if m:
            blocks.append({"kind": "heading", "level": len(m.group(1)), "text": clean_inline(m.group(2))})
            i += 1
            continue

        m = _CHECKBOX.match(line)
        if m:
            blocks.append({"kind": "checkbox", "checked": m.group(1).lower() == "x", "text": clean_inline(m.group(2))})
            i += 1
            continue

        m = _ORDERED.match(line)
        if m:
            blocks.append({"kind": "list", "ordered": True, "marker": f"{m.group(1)}.", "text": clean_inline(m.group(2))})
            i += 1
            continue

        m = _UNORDERED.match(line)
        if m and not _RULE.match(line):
            blocks.append({"kind": "list", "ordered": False, "marker": "•", "text": clean_inline(m.group(1))})
            i += 1
            continue

        if _RULE.match(line):
            blocks.append({"kind": "rule"})
            i += 1
            continue

        m = _QUOTE.match(line)
        if m:
            blocks.append({"kind": "quote", "text": clean_inline(m.group(1))})
            i += 1
            continue

        # Parágrafo: acumula linhas comuns consecutivas
        para = [line]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith("|")
                or nxt.startswith(">")
                or nxt.startswith("#")
                or _RULE.match(nxt)
                or _CHECKBOX.match(nxt)
                or _ORDERED.match(nxt)
                or _UNORDERED.match(nxt)
            ):
                break
            para.append(nxt)
            i += 1
        blocks.append({"kind": "paragraph", "text": clean_inline(" ".join(para))})
    return blocks
