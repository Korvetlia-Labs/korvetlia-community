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
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def platform_data_dir() -> Path:
    """Diretório de dados por usuário, convencional em cada sistema."""
    if sys.platform.startswith("win"):
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))


def default_db_path() -> Path:
    """Banco local; KORVETLIA_DB sempre tem precedência."""
    env = os.environ.get("KORVETLIA_DB")
    if env:
        return Path(env)
    return platform_data_dir() / "korvetlia-community" / "korvetlia.db"


def _bases():
    env = os.environ.get("KORVETLIA_DATA_DIR")
    if env:
        yield Path(env)
    yield ROOT
    try:
        yield Path(sysconfig.get_path("data")) / "share" / "korvetlia-community"
    except Exception:  # sysconfig pode não ter o esquema em ambientes exóticos  # nosec B110
        pass


def data_path(*parts: str) -> Path | None:
    """Primeiro caminho existente para ``parts`` ou None."""
    for base in _bases():
        candidate = base.joinpath(*parts)
        if candidate.exists():
            return candidate
    return None
