# SPDX-License-Identifier: MIT
"""Rótulos únicos para seletores de interface (sem dependência de Kivy)."""

from __future__ import annotations


def unique_party_labels(parties: list[dict]) -> dict[str, str]:
    """Mapeia rótulo único -> id da parte.

    Nomes repetidos ganham sufixo do documento (ou do id) e, se ainda houver
    colisão, um contador — nenhuma parte pode desaparecer de um seletor.
    """
    labels: dict[str, str] = {}
    seen: set[str] = set()
    for party in parties:
        base = label = party["name"]
        suffix = party.get("document") or party["id"][:8]
        n = 0
        while label in seen:
            n += 1
            label = f"{base} ({suffix})" if n == 1 else f"{base} ({suffix}-{n})"
        seen.add(label)
        labels[label] = party["id"]
    return labels
