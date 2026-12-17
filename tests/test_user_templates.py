# SPDX-License-Identifier: MIT
"""Testes do ciclo de vida das cópias editáveis de templates/kits."""

from __future__ import annotations


def test_use_official_template_creates_editable_copy(env):
    uid = env.library.use_item("templates", "tpl-fluxo-caixa")
    item = env.library.get_user_template(uid)
    assert item["source_id"] == "tpl-fluxo-caixa"
    assert item["source_kind"] == "templates"
    assert item["name"].startswith("Fluxo de caixa semanal")
    assert "# Fluxo de caixa" in item["content"]
    assert [i["id"] for i in env.library.list_user_templates()] == [uid]


def test_duplicate_user_template_creates_new_copy(env):
    uid = env.library.use_item("kits", "kit-mei")
    dup = env.library.duplicate_user_template(uid)
    assert dup != uid
    assert env.library.get_user_template(dup)["content"] == env.library.get_user_template(uid)["content"]
    assert len(env.library.list_user_templates()) == 2


def test_update_and_delete_user_template(env):
    uid = env.library.use_item("templates", "tpl-contas-pagar")
    env.library.update_user_template(uid, name="Meu controle de pagar", content="# Editado\n")
    item = env.library.get_user_template(uid)
    assert item["name"] == "Meu controle de pagar" and item["content"] == "# Editado\n"
    env.library.delete_user_template(uid)
    assert env.library.get_user_template(uid) is None


def test_user_template_is_searchable_by_content(env):
    uid = env.library.use_item("templates", "tpl-dre-simplificado")
    assert [i["id"] for i in env.library.list_user_templates(search="EDITADO")] == []
    env.library.update_user_template(uid, content="# EDITADO no conteúdo")
    assert [i["id"] for i in env.library.list_user_templates(search="editado")] == [uid]


def test_invalid_template_is_rejected(env):
    import pytest

    with pytest.raises(ValueError):
        env.library.use_item("templates", "nao-existe")
    with pytest.raises(ValueError):
        env.library.use_item("invalido", "tpl-fluxo-caixa")


def test_user_templates_survive_backup_restore(env, tmp_path):
    uid = env.library.use_item("templates", "tpl-proposta-comercial")
    backup = env.import_export.export_backup_zip(tmp_path / "b.zip")
    env.library.delete_user_template(uid)
    assert env.library.get_user_template(uid) is None
    env.import_export.restore_backup_zip(backup)
    assert env.library.get_user_template(uid) is not None


def test_export_user_template_to_markdown(env, tmp_path):
    uid = env.library.use_item("kits", "kit-oficina")
    out = env.library.export_user_template(uid, tmp_path)
    assert out.exists() and out.suffix == ".md"
    assert "Kit para oficinas" in out.read_text(encoding="utf-8")
