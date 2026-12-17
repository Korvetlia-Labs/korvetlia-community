# SPDX-License-Identifier: MIT
"""Resolução dos recursos empacotados (assets, libraries, schema).

Ordem de busca:
1. ``KORVETLIA_DATA_DIR`` (override explícito);
2. raiz do projeto/executável (desenvolvimento e bundles PyInstaller);
3. ``<prefixo Python>/share/korvetlia-community`` (wheel instalado via pip).

A ausência de um recurso nunca derruba o app: catálogos e migrações têm
cópias embutidas em ``core/embedded_data.py``.
"""

from __future__ import annotations

import os
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _bases():
    env = os.environ.get("KORVETLIA_DATA_DIR")
    if env:
        yield Path(env)
    yield ROOT
    try:
        yield Path(sysconfig.get_path("data")) / "share" / "korvetlia-community"
    except Exception:  # sysconfig pode não ter o esquema em ambientes exóticos
        pass


def data_path(*parts: str) -> Path | None:
    """Primeiro caminho existente para ``parts`` ou None."""
    for base in _bases():
        candidate = base.joinpath(*parts)
        if candidate.exists():
            return candidate
    return None
