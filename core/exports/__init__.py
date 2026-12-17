# SPDX-License-Identifier: MIT
"""Exportação universal de dados (ODS, XLSX, CSV, PDF, Markdown, JSON).

Uso:
    from core.exports import Dataset, export_dataset
    ds = Dataset("Meus dados", ["Nome", "Valor"], [["A", 10]], kinds={"Valor": "money"})
    caminhos = export_dataset(ds, "/pasta", ["ods", "pdf"])
"""

from __future__ import annotations

from pathlib import Path

from .dataset import Dataset
from .datasets import BUILDERS, LABELS, available_datasets, build_dataset
from .writers import WRITERS, slugify

__all__ = [
    "Dataset",
    "FORMATS",
    "LABELS",
    "available_datasets",
    "build_dataset",
    "export_dataset",
    "slugify",
]

FORMATS = tuple(WRITERS)


def export_dataset(dataset: Dataset, dest_dir: str | Path, formats: str | list[str] | tuple[str, ...] = "csv") -> dict[str, Path]:
    """Escreve o dataset nos formatos pedidos; devolve {formato: caminho}."""
    if isinstance(formats, str):
        formats = [formats]
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    out: dict[str, Path] = {}
    base = slugify(dataset.title)
    for fmt in formats:
        if fmt not in WRITERS:
            raise ValueError(f"formato não suportado: {fmt} (use {'|'.join(WRITERS)})")
        ext, writer = WRITERS[fmt]
        path = dest / f"{base}{ext}"
        out[fmt] = writer(dataset, path)
    return out
