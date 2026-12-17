# SPDX-License-Identifier: MIT
"""Auditoria de qualidade, consistência e busca das bibliotecas oficiais (templates/kits)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "libraries"


def _catalog(kind: str) -> list[dict]:
    return json.loads((LIB / kind / "catalog.json").read_text(encoding="utf-8"))


def _all_items():
    for kind in ("templates", "kits"):
        for item in _catalog(kind):
            yield kind, item


def _content(kind: str, item: dict) -> str:
    return (LIB / kind / item["file"]).read_text(encoding="utf-8")


def _tables(text: str):
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|"):
            block = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            yield block
        else:
            i += 1


def _cells(row: str) -> list[str]:
    stripped = row.strip()
    assert stripped.startswith("|") and stripped.endswith("|"), row
    return [c.strip() for c in stripped.strip("|").split("|")]


# -- busca -------------------------------------------------------------------
def test_official_search_by_content_finds_items(env):
    # Frase que só existe no conteúdo (não está em nome/descrição/tags).
    hits = [i["id"] for i in env.library.list_items("templates", search="Não confunda competência com caixa")]
    assert hits == ["tpl-dre-simplificado"]
    # "Checklist de revisão" está no conteúdo de todos os itens oficiais.
    assert len(env.library.list_items("templates", search="Checklist de revisão")) == 21
    assert len(env.library.list_items("kits", search="Checklist de revisão")) == 12
    assert [i["id"] for i in env.library.list_items("kits", search="ROTINA DO MEI")] == ["kit-mei"]


def test_official_search_is_accent_insensitive(env):
    assert [i["id"] for i in env.library.list_items("templates", search="formacao de preco")] == ["tpl-formacao-preco"]
    assert "tpl-conciliacao" in [i["id"] for i in env.library.list_items("templates", search="conciliacao")]
    # busca combinada com categoria e favoritos continua funcionando
    assert [i["id"] for i in env.library.list_items("kits", category="MEI", search="mei")] == ["kit-mei"]
    env.library.toggle_favorite("templates", "tpl-dre-simplificado")
    favs = env.library.list_items("templates", search="nao confunda competencia com caixa", favorites_only=True)
    assert [i["id"] for i in favs] == ["tpl-dre-simplificado"]


def test_user_template_search_is_accent_insensitive_and_filters_category(env):
    uid = env.library.use_item("templates", "tpl-fluxo-caixa")
    env.library.update_user_template(uid, content="# Relatório de Conciliação\n")
    assert [i["id"] for i in env.library.list_user_templates(search="conciliacao")] == [uid]
    assert [i["id"] for i in env.library.list_user_templates(search="relatorio")] == [uid]
    assert [i["id"] for i in env.library.list_user_templates(category="Financeiro")] == [uid]
    assert env.library.list_user_templates(category="Vendas") == []


# -- conteúdo ----------------------------------------------------------------
def test_every_markdown_table_has_consistent_columns():
    problems = []
    for kind, item in _all_items():
        for block in _tables(_content(kind, item)):
            header = _cells(block[0])
            assert len(block) >= 3, (item["id"], "tabela sem linhas de dados")
            sep = _cells(block[1])
            if len(sep) != len(header) or not all(re.fullmatch(r":?-{2,}:?", c) for c in sep):
                problems.append(f"{item['id']}: separador inválido {block[1]!r}")
            for row in block[2:]:
                if len(_cells(row)) != len(header):
                    problems.append(f"{item['id']}: linha com {len(_cells(row))} colunas (esperado {len(header)}): {row!r}")
    assert problems == []


def test_content_has_no_broken_quotes_or_placeholders():
    problems = []
    for kind, item in _all_items():
        text = _content(kind, item)
        if "''" in text:
            problems.append(f"{item['id']}: aspas quebradas ''")
        if text.count("**") % 2:
            problems.append(f"{item['id']}: negrito ** desbalanceado")
        for token in ("TODO", "FIXME", "lorem", "xxx"):
            if token.lower() in text.lower():
                problems.append(f"{item['id']}: placeholder {token}")
        if not text.endswith("\n"):
            problems.append(f"{item['id']}: sem quebra de linha final")
    assert problems == []


def test_content_metadata_and_required_sections():
    problems = []
    seen_ids: set[str] = set()
    for kind in ("templates", "kits"):
        catalog = _catalog(kind)
        files_on_disk = {p.name for p in (LIB / kind).glob("*.md")}
        files_in_catalog = set()
        for item in catalog:
            files_in_catalog.add(item["file"])
            for field in ("id", "name", "description", "category", "tags", "version", "format", "file", "license", "audience"):
                if not item.get(field):
                    problems.append(f"{kind}/{item.get('id')}: campo ausente {field}")
            if item["license"] != "MIT":
                problems.append(f"{kind}/{item['id']}: licença diferente de MIT")
            if item["format"] != "markdown":
                problems.append(f"{kind}/{item['id']}: formato diferente de markdown")
            if item["id"] in seen_ids:
                problems.append(f"id duplicado: {item['id']}")
            seen_ids.add(item["id"])
            if item["id"] not in Path(item["file"]).stem:
                problems.append(f"{item['id']}: arquivo {item['file']} não corresponde ao id")
            text = _content(kind, item)
            first = text.splitlines()[0] if text.splitlines() else ""
            if first != f"# {item['name']}":
                problems.append(f"{item['id']}: título H1 {first!r} difere do catálogo {item['name']!r}")
            for required in ("**Finalidade:**", "**Público:**", "**Licença:** MIT", "## Como utilizar", "## Checklist de revisão"):
                if required not in text:
                    problems.append(f"{item['id']}: seção obrigatória ausente {required}")
        if files_on_disk != files_in_catalog:
            problems.append(f"{kind}: arquivos fora do catálogo {sorted(files_on_disk ^ files_in_catalog)}")
    assert problems == []


def test_cross_references_and_spreadsheet_sheets_exist():
    from spreadsheet.generate import SHEETS

    sheet_names = {s[0] for s in SHEETS}
    catalog_ids = {item["id"] for _, item in _all_items()}
    problems = []
    for kind, item in _all_items():
        text = _content(kind, item)
        for ref in re.findall(r"\b(?:tpl|kit)-[a-z0-9-]+\b", text):
            if ref not in catalog_ids:
                problems.append(f"{item['id']}: referência inexistente {ref}")
        for sheet in re.findall(r"`([^`]+)`", text):
            if sheet not in sheet_names:
                problems.append(f"{item['id']}: aba citada não existe na planilha: {sheet}")
    assert problems == []


def test_content_does_not_promise_nonexistent_features():
    problems = []
    for kind, item in _all_items():
        text = _content(kind, item)
        low = text.lower()
        if "calculadora de comissões" in low:
            problems.append(f"{item['id']}: cita calculadora de comissões (não existe no app)")
        if "dashboard" in low:
            problems.append(f"{item['id']}: usa 'dashboard' em vez de 'Painel geral'")
    assert problems == []


def test_examples_are_consistent():
    by_id = {item["id"]: _content(kind, item) for kind, item in _all_items()}

    # DRE: todas as linhas têm exatamente 2 colunas (linha | valor)
    for block in _tables(by_id["tpl-dre-simplificado"]):
        assert all(len(_cells(r)) == 2 for r in block)

    # Orçamento: linha de resultado fecha com receitas − custos − despesas − impostos
    orc = [_cells(r) for block in _tables(by_id["tpl-orcamento-empresarial"]) for r in block[2:]]
    result = next(r for r in orc if r[0].replace("*", "") == "Resultado do mês")
    num = lambda s: float(s.replace("**", "").replace("+", "").replace("R$", "").replace(",", ".").strip())  # noqa: E731
    assert num(result[1]) == pytest.approx(20000 - 9000 - 5000 - 1500)
    assert num(result[2]) == pytest.approx(18500 - 8400 - 5600 - 1400)
    assert num(result[3]) == pytest.approx(num(result[2]) - num(result[1]))

    # Fluxo de caixa: saldo final = saldo inicial + entrada − saída
    fluxo = [_cells(r) for block in _tables(by_id["tpl-fluxo-caixa"]) for r in block[2:]]
    saldos = [float(r[5].replace(".", "").replace(",", ".")) for r in fluxo]
    assert saldos == pytest.approx([1000.0, 1500.0, 700.0])

    # Formação de preço: custo 60 / margem 40% = 100; markup 66,67%
    assert "R$ 100,00" in by_id["tpl-formacao-preco"] and "66,67%" in by_id["tpl-formacao-preco"]

    # Funil: conversões 8/20, 3/8, 2/3
    funil = [_cells(r) for block in _tables(by_id["tpl-funil-conversao"]) for r in block[2:]]
    qtds = [float(r[1]) for r in funil]
    convs = [r[3] for r in funil[1:]]
    assert convs[0] == f"{qtds[1] / qtds[0] * 100:.2f}".replace(".", ",") + "%"
    assert convs[1] == f"{qtds[2] / qtds[1] * 100:.2f}".replace(".", ",") + "%"
    assert convs[2] == f"{qtds[3] / qtds[2] * 100:.2f}".replace(".", ",") + "%"


# -- estoque mínimo ----------------------------------------------------------
def test_low_stock_requires_configured_minimum_and_dashboard_counts_it(env):
    env.catalog.create_product("SKU-OK", "Normal", price_cents=100, stock_milli=5000, min_stock_milli=1000)
    env.catalog.create_product("SKU-ZERO", "Sem mínimo definido", price_cents=100, stock_milli=0, min_stock_milli=0)
    env.catalog.create_product("SKU-LOW", "Baixo", price_cents=100, stock_milli=1000, min_stock_milli=1000)
    env.catalog.create_product("SV-1", "Serviço", kind="service", price_cents=100, min_stock_milli=5000)
    assert [p["sku"] for p in env.catalog.low_stock()] == ["SKU-LOW"]
    assert env.dashboard.summary()["low_stock_count"] == 1


def test_create_product_rejects_negative_min_stock_and_low_stock_clears_after_restock(env):
    with pytest.raises(ValueError):
        env.catalog.create_product("SKU-NEG", "Negativo", price_cents=100, min_stock_milli=-1)
    pid = env.catalog.create_product("SKU-R", "Repor", price_cents=100, stock_milli=1000, min_stock_milli=2000)
    assert [p["sku"] for p in env.catalog.low_stock()] == ["SKU-R"]
    env.catalog.adjust_stock(pid, "in", 1500)
    assert env.catalog.low_stock() == []
    # reduzir o mínimo também remove o alerta
    pid2 = env.catalog.create_product("SKU-M", "Mínimo zero", price_cents=100, stock_milli=0, min_stock_milli=0)
    assert env.catalog.low_stock() == []
    env.catalog.update_product(pid2, min_stock_milli=1000)
    assert [p["sku"] for p in env.catalog.low_stock()] == ["SKU-M"]
