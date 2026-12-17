# SPDX-License-Identifier: MIT
"""Gerador de PDF mínimo (A4, tabelas) sem dependências externas.

Produz PDF 1.4 válido com fontes padrão Helvetica (WinAnsi), usado para
relatórios legíveis/imprimíveis. Não é um renderizador de Markdown: escreve
título, subtítulo, tabela com cabeçalho repetido por página e rodapé numerado.
"""

from __future__ import annotations

from .dataset import Dataset

PAGE_W, PAGE_H = 595, 842  # A4 em pontos
MARGIN = 40
FONT_SIZE = 8
LEADING = 10
CHAR_W = 0.5  # largura média aproximada de caractere em Helvetica


def _escape(text) -> str:
    raw = str(text).encode("cp1252", errors="replace").decode("cp1252")
    return raw.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap(text: str, width_pt: float, font_size: int = FONT_SIZE) -> list[str]:
    max_chars = max(1, int((width_pt - 6) / (CHAR_W * font_size)))
    lines: list[str] = []
    for paragraph in str(text).splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if len(candidate) <= max_chars:
                line = candidate
            else:
                if line:
                    lines.append(line)
                while len(word) > max_chars:
                    lines.append(word[:max_chars])
                    word = word[max_chars:]
                line = word
        if line:
            lines.append(line)
    return lines or [""]


def _column_widths(dataset: Dataset, usable: int) -> list[float]:
    weights = []
    for i, col in enumerate(dataset.columns):
        longest = len(str(col))
        for row in dataset.rows[:200]:
            longest = max(longest, len(str(row[i])))
        weights.append(max(min(longest, 40), 4))
    total = sum(weights)
    widths = [usable * w / total for w in weights]
    # nenhuma coluna menor que 36pt
    for i, w in enumerate(widths):
        if w < 36:
            widths[i] = 36
    scale = usable / sum(widths)
    return [w * scale for w in widths]


def render_pdf(dataset: Dataset, subtitle: str = "") -> bytes:
    usable = PAGE_W - 2 * MARGIN
    widths = _column_widths(dataset, usable)
    pages: list[list[str]] = []
    ops: list[str] = []
    y = PAGE_H - MARGIN

    def new_page(first: bool = False):
        nonlocal ops, y
        if ops:
            pages.append(ops)
        ops = []
        y = PAGE_H - MARGIN
        if first:
            ops.append(f"BT /F2 16 Tf 0.05 0.35 0.25 rg {MARGIN} {y - 16} Td ({_escape(dataset.title)}) Tj ET")
            y -= 26
            if subtitle:
                ops.append(f"BT /F1 9 Tf 0.3 0.35 0.33 rg {MARGIN} {y - 10} Td ({_escape(subtitle)}) Tj ET")
                y -= 18
        else:
            ops.append(f"BT /F2 10 Tf 0.05 0.35 0.25 rg {MARGIN} {y - 12} Td ({_escape(dataset.title)} (cont.)) Tj ET")
            y -= 22
        y -= 8

    def draw_header():
        nonlocal y
        lines = [_wrap(str(c), w) for c, w in zip(dataset.columns, widths)]
        height = max(len(x) for x in lines) * LEADING + 4
        ops.append(f"0.87 0.94 0.90 rg {MARGIN} {y - height} {usable} {height} re f")
        x = MARGIN
        for i, cell_lines in enumerate(lines):
            for j, line in enumerate(cell_lines):
                ops.append(
                    f"BT /F2 {FONT_SIZE} Tf 0.05 0.2 0.15 rg {x + 3} {y - LEADING * (j + 1) + 1} Td ({_escape(line)}) Tj ET"
                )
            x += widths[i]
        y -= height
        ops.append(f"0.55 0.62 0.58 RG 0.6 w {MARGIN} {y} m {MARGIN + usable} {y} l S")

    def draw_row(values):
        nonlocal y
        lines = [_wrap("" if v is None else str(v), w) for v, w in zip(values, widths)]
        height = max(len(x) for x in lines) * LEADING + 4
        if y - height < MARGIN + 18:
            new_page()
            draw_header()
        x = MARGIN
        for i, cell_lines in enumerate(lines):
            for j, line in enumerate(cell_lines):
                ops.append(
                    f"BT /F1 {FONT_SIZE} Tf 0.1 0.13 0.12 rg {x + 3} {y - LEADING * (j + 1) + 1} Td ({_escape(line)}) Tj ET"
                )
            x += widths[i]
        y -= height
        ops.append(f"0.85 0.88 0.86 RG 0.4 w {MARGIN} {y} m {MARGIN + usable} {y} l S")

    new_page(first=True)
    draw_header()
    for row in dataset.rows:
        display = [dataset.display(v, col) for v, col in zip(row, dataset.columns)]
        draw_row(display)
    if not dataset.rows:
        ops.append(f"BT /F1 9 Tf 0.35 0.4 0.38 rg {MARGIN} {y - 14} Td (Nenhum registro.) Tj ET")
        y -= 22
    pages.append(ops)

    for index, page in enumerate(pages, start=1):
        page.append(
            f"BT /F1 7 Tf 0.45 0.5 0.47 rg {MARGIN} 18 Td (Korvetlia Community  ·  página {index} de {len(pages)}) Tj ET"
        )
    return _serialize(["\n".join(page) for page in pages])


def _serialize(pages: list[str]) -> bytes:
    objs: dict[int, bytes] = {}
    kids = []
    next_num = 5
    for content in pages:
        page_num, content_num = next_num, next_num + 1
        next_num += 2
        kids.append(page_num)
        stream = content.encode("cp1252", errors="replace")
        objs[content_num] = b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
        objs[page_num] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_num} 0 R >>"
        ).encode()
    objs[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[2] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
    objs[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    objs[4] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = {}
    for num in range(1, max(objs) + 1):
        offsets[num] = len(out)
        out += f"{num} 0 obj\n".encode() + objs[num] + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {max(objs) + 1}\n".encode() + b"0000000000 65535 f \n"
    for num in range(1, max(objs) + 1):
        out += f"{offsets[num]:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {max(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)
