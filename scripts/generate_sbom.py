# SPDX-License-Identifier: MIT
"""Gera um SBOM CycloneDX 1.5 (JSON) do ambiente Python instalado.

Uso: python scripts/generate_sbom.py [saida.json] [--all]

Por padrão inclui apenas o fecho de dependências de runtime do projeto
(Requires-Dist sem extras, resolvido nas distribuições instaladas) — ferramentas
de desenvolvimento/teste não entram no SBOM da release. Use ``--all`` para
listar todas as distribuições do ambiente.

Sem dependências externas: lê os metadados via importlib.metadata.
"""

from __future__ import annotations

import json
import re
import sys
import uuid
from importlib import metadata
from pathlib import Path

PROJECT = "korvetlia-community"
_NAME = re.compile(r"^[A-Za-z0-9_.\-]+")


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _installed() -> dict[str, metadata.Distribution]:
    return {_norm(d.metadata["Name"] or ""): d for d in metadata.distributions() if d.metadata["Name"]}


def _requirement_name(req: str) -> str | None:
    """Nome da dependência; ignora requirements de extras (extra == '...')."""
    req = req.strip()
    if not req or "extra ==" in req:
        return None
    m = _NAME.match(req)
    return m.group(0) if m else None


def _root_requirements() -> list[str]:
    try:
        dist = metadata.distribution(PROJECT)
        return list(dist.requires or [])
    except metadata.PackageNotFoundError:
        # ambiente sem o projeto instalado: lê do pyproject.toml
        try:
            import tomllib

            data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
            return list(data["project"].get("dependencies", []))
        except Exception:
            return []


def _closure() -> list[metadata.Distribution]:
    installed = _installed()
    pending = [_requirement_name(r) for r in _root_requirements()]
    seen: set[str] = set()
    out = []
    while pending:
        name = pending.pop()
        if not name:
            continue
        key = _norm(name)
        if key in seen or key not in installed:
            continue
        seen.add(key)
        dist = installed[key]
        out.append(dist)
        pending.extend(_requirement_name(r) for r in (dist.requires or []))
    if PROJECT in {_norm(d.metadata["Name"]) for d in out}:
        out.sort(key=lambda d: (d.metadata["Name"] or "").lower() != PROJECT)
    return sorted(out, key=lambda d: (_norm(d.metadata["Name"] or "") != PROJECT, (d.metadata["Name"] or "").lower()))


def _component(dist: metadata.Distribution) -> dict:
    name = dist.metadata["Name"]
    component = {
        "type": "library",
        "name": name,
        "version": dist.version,
        "purl": f"pkg:pypi/{_norm(name)}@{dist.version}",
        "scope": "required",
    }
    license_field = dist.metadata.get("License-Expression") or dist.metadata.get("License") or ""
    if license_field and len(license_field) < 120:
        component["licenses"] = [{"license": {"name": license_field.strip()}}]
    return component


def build_sbom(all_distributions: bool = False) -> dict:
    dists = sorted(metadata.distributions(), key=lambda d: (d.metadata["Name"] or "").lower()) if all_distributions else _closure()
    components = [_component(d) for d in dists if d.metadata["Name"]]
    root = next((c for c in components if _norm(c["name"]) == PROJECT), None)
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
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = Path(args[0]) if args else Path("sbom.cdx.json")
    sbom = build_sbom(all_distributions="--all" in sys.argv)
    out.write_text(json.dumps(sbom, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SBOM com {len(sbom['components'])} componentes -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
