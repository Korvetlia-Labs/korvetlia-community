# SPDX-License-Identifier: MIT
"""Gera um SBOM CycloneDX 1.5 (JSON) do ambiente Python instalado.

Uso: python scripts/generate_sbom.py [saida.json]
Sem dependências externas: lê os metadados das distribuições instaladas.
"""

from __future__ import annotations

import json
import sys
import uuid
from importlib import metadata
from pathlib import Path

PROJECT = "korvetlia-community"


def build_sbom() -> dict:
    components = []
    for dist in sorted(metadata.distributions(), key=lambda d: (d.metadata["Name"] or "").lower()):
        name = dist.metadata["Name"]
        if not name:
            continue
        component = {
            "type": "library",
            "name": name,
            "version": dist.version,
            "purl": f"pkg:pypi/{name.lower().replace('_', '-')}@{dist.version}",
        }
        license_field = dist.metadata.get("License-Expression") or dist.metadata.get("License") or ""
        if license_field and len(license_field) < 120:
            component["licenses"] = [{"license": {"name": license_field.strip()}}]
        components.append(component)
    root = next((c for c in components if c["name"].lower() == PROJECT), None)
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'korvetlia-community-sbom')}",
        "version": 1,
        "metadata": {
            "tools": [{"vendor": "Korvetlia", "name": "generate_sbom.py"}],
            "component": root or {"type": "application", "name": PROJECT},
        },
        "components": components,
    }


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("sbom.cdx.json")
    sbom = build_sbom()
    out.write_text(json.dumps(sbom, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SBOM com {len(sbom['components'])} componentes -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
