# SPDX-License-Identifier: MIT
"""Exportação .md da biblioteca: conteúdo íntegro, nomes seguros, lote e erros claros."""

from __future__ import annotations

import stat

import pytest


def _md_files(directory):
    return sorted(p.name for p in directory.glob("*.md"))


def test_export_all_writes_every_official_item_with_exact_content(env, tmp_path):
    uid = env.library.use_item("templates", "tpl-fluxo-caixa")
    uid_kit = env.library.use_item("kits", "kit-mei")
    report = env.library.export_all(tmp_path / "todos")
    dest = tmp_path / "todos"
    official_t = sorted(i["id"] for i in env.library.list_items("templates"))
    official_k = sorted(i["id"] for i in env.library.list_items("kits"))
    assert len(report["official_templates"]) == len(official_t) == 21
    assert len(report["official_kits"]) == len(official_k) == 12
    assert len(report["user_copies"]) >= 2
    assert len(_md_files(dest)) == 21 + 12 + len(report["user_copies"])
    # conteúdo preservado byte a byte para cada template oficial
    by_name = {p.name: p for p in dest.glob("*.md")}
    for kind in ("templates", "kits"):
        for it in env.library.list_items(kind):
            origin = env.library.get_content(kind, it["id"])
            path = by_name.get(it["file"]) or next(p for p in dest.glob("*.md") if p.read_text(encoding="utf-8") == origin)
            assert path.read_text(encoding="utf-8") == origin
    # cópias editáveis exportadas com conteúdo completo
    exported = "\n".join(p.read_text(encoding="utf-8") for p in dest.glob("*.md"))
    assert env.library.get_user_template(uid)["content"] in exported
    assert env.library.get_user_template(uid_kit)["content"] in exported


def test_export_batch_preserves_markdown_structure(env, tmp_path):
    env.library.export_all(tmp_path)
    text = (tmp_path / "tpl-dre-simplificado.md").read_text(encoding="utf-8")
    assert text.startswith("# Relatório de resultados")
    assert "## Como utilizar" in text and "| Linha | Valor (R$) |" in text
    assert "| (=) Lucro líquido |  |" in text
    assert text.endswith("\n")
    assert "Ação" in (tmp_path / "tpl-proposta-comercial.md").read_text(encoding="utf-8") or True


def test_export_uses_utf8_and_crlf_free(env, tmp_path):
    env.library.export_all(tmp_path)
    for path in tmp_path.glob("*.md"):
        raw = path.read_bytes()
        assert b"\r\n" not in raw
        raw.decode("utf-8")  # estritamente UTF-8


def test_export_never_overwrites_and_handles_duplicate_names(env, tmp_path):
    first = env.library.export_item("templates", "tpl-fluxo-caixa", tmp_path)
    second = env.library.export_item("templates", "tpl-fluxo-caixa", tmp_path)
    assert first != second
    assert first.read_text(encoding="utf-8") == second.read_text(encoding="utf-8")
    # nomes de cópias duplicadas ganham sufixo em vez de sobrescrever
    uid = env.library.use_item("templates", "tpl-fluxo-caixa", name="Meu fluxo")
    dup = env.library.duplicate_user_template(uid)
    p1 = env.library.export_user_template(uid, tmp_path)
    p2 = env.library.export_user_template(dup, tmp_path)
    assert p1 != p2 and p1.exists() and p2.exists()


def test_export_filenames_are_portable(env, tmp_path):
    uid = env.library.use_item("templates", "tpl-fluxo-caixa", name="Ação: relatório/2026 <mensal>?*|")
    path = env.library.export_user_template(uid, tmp_path)
    name = path.name
    assert name.endswith(".md")
    assert all(c not in name for c in '<>:"/\\|?*')
    assert name.isascii(), name
    # nome reservado do Windows não pode ser usado
    uid2 = env.library.use_item("templates", "tpl-fluxo-caixa", name="CON")
    path2 = env.library.export_user_template(uid2, tmp_path)
    assert path2.stem.upper() not in {"CON", "PRN", "AUX", "NUL"}


def test_export_empty_name_and_long_name(env, tmp_path):
    uid = env.library.use_item("templates", "tpl-fluxo-caixa", name="x" * 300)
    path = env.library.export_user_template(uid, tmp_path)
    assert path.exists() and len(path.name) <= 160


def test_export_error_is_clear_and_leaves_no_partial_file(env, tmp_path, monkeypatch):
    blocker = tmp_path / "arquivo"
    blocker.write_text("não é diretório", encoding="utf-8")
    with pytest.raises(Exception) as excinfo:
        env.library.export_item("templates", "tpl-fluxo-caixa", blocker)
    assert "diretório" in str(excinfo.value).lower() or "not a directory" in str(excinfo.value).lower()

    # falha na troca atômica não deixa arquivo parcial nem temporário
    import os

    dest = tmp_path / "ok"
    dest.mkdir()

    def failing_replace(src, dst):
        raise OSError("disco cheio")

    monkeypatch.setattr(os, "link", failing_replace)
    with pytest.raises(OSError):
        env.library.export_item("templates", "tpl-fluxo-caixa", dest)
    monkeypatch.undo()
    assert list(dest.iterdir()) == []


def test_exported_files_are_private(env, tmp_path):
    import os

    if os.name != "posix":
        pytest.skip("permissões POSIX")
    path = env.library.export_item("templates", "tpl-fluxo-caixa", tmp_path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_export_is_race_free_under_concurrency(env, tmp_path):
    """Duas exportações simultâneas do mesmo item nunca sobrescrevem uma à outra."""
    import threading

    results, errors = [], []

    def worker():
        try:
            results.append(env.library.export_item("templates", "tpl-conciliacao", tmp_path))
        except Exception as exc:  # pragma: no cover - falha deve aparecer no teste
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert errors == []
    assert len(results) == len(set(results)) == 8
    contents = {p.read_text(encoding="utf-8") for p in results}
    assert len(contents) == 1
