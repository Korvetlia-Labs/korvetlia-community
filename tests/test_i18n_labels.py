# SPDX-License-Identifier: MIT
"""Rótulos pt-BR dos códigos internos (enums) exibidos na interface."""

from __future__ import annotations

from core.i18n import ENUM_LABELS, choices, enum_label, normalize_choice, t


def test_navigation_strings_are_pt_br():
    assert t("nav.dashboard") == "Painel"
    assert t("nav.templates") == "Templates"
    assert t("nav.kits") == "Kits"


def test_every_internal_enum_has_portuguese_label():
    from core.services.crm_service import ACTIVITY_KINDS, PARTY_KINDS, STAGES
    from core.services.finance_service import ACCOUNT_KINDS
    from core.services.finance_service import PREFIX as FIN_PREFIX
    from core.services.sales_service import PREFIX as SALE_PREFIX

    assert set(PARTY_KINDS) <= set(ENUM_LABELS["party_kind"])
    assert set(STAGES) <= set(ENUM_LABELS["opportunity_stage"])
    assert set(ACTIVITY_KINDS) <= set(ENUM_LABELS["activity_kind"])
    assert set(ACCOUNT_KINDS) <= set(ENUM_LABELS["account_kind"])
    assert set(FIN_PREFIX) <= set(ENUM_LABELS["finance_direction"])
    assert set(SALE_PREFIX) <= set(ENUM_LABELS["sale_kind"])
    assert {"product", "service"} <= set(ENUM_LABELS["product_kind"])
    assert {"pending", "partial", "paid", "cancelled"} <= set(ENUM_LABELS["finance_status"])
    assert {"draft", "confirmed", "paid", "cancelled"} <= set(ENUM_LABELS["sale_status"])
    assert {"active", "ended", "cancelled"} <= set(ENUM_LABELS["contract_status"])
    assert {"active", "paused", "done", "cancelled"} <= set(ENUM_LABELS["project_status"])
    for group, labels in ENUM_LABELS.items():
        assert all(lbl and lbl != code for code, lbl in labels.items()), group


def test_enum_label_and_normalize_choice_accept_both_forms():
    assert enum_label("party_kind", "customer") == "Cliente"
    assert enum_label("party_kind", "desconhecido") == "desconhecido"
    assert normalize_choice("party_kind", "cliente") == "customer"
    assert normalize_choice("party_kind", "Cliente") == "customer"
    assert normalize_choice("party_kind", "supplier") == "supplier"
    assert normalize_choice("party_kind", "", default="customer") == "customer"
    # valor inválido segue adiante para o serviço rejeitar com mensagem clara
    assert normalize_choice("party_kind", "banana") == "banana"
    assert choices("theme") == ["Claro", "Escuro"]
