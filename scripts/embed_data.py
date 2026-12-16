# SPDX-License-Identifier: MIT
"""Gera core/embedded_data.py a partir de schema/ e libraries/ (fontes canônicas).

Uso:  python scripts/embed_data.py
O módulo gerado permite que o pacote instalado (wheel) e o executável encontrem
migrações e bibliotecas mesmo sem as pastas de dados ao lado. Teste de drift em
tests/test_library_schema.py falha se as fontes mudarem sem regenerar.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    migrations = {}
    for path in sorted((ROOT / "schema" / "migrations").glob("*.sql")):
        migrations[int(path.name.split("_", 1)[0])] = path.read_text(encoding="utf-8")
    catalogs, contents = {}, {}
    for kind in ("templates", "kits"):
        catalogs[kind] = json.loads((ROOT / "libraries" / kind / "catalog.json").read_text(encoding="utf-8"))
        contents[kind] = {}
        for item in catalogs[kind]:
            contents[kind][item["id"]] = (ROOT / "libraries" / kind / item["file"]).read_text(encoding="utf-8")
    out = ROOT / "core" / "embedded_data.py"
    out.write_text(
        "# SPDX-License-Identifier: MIT\n# ruff: noqa: E501  (arquivo de dados gerado; linhas longas são esperadas)\n"
        '"""Dados embutidos GERADOS por scripts/embed_data.py — NÃO EDITE manualmente.\n\n'
        "Migrações SQL e bibliotecas Community para instalações empacotadas (wheel/executável),\n"
        'onde as pastas schema/ e libraries/ podem não estar presentes ao lado do código."""\n\n'
        f"MIGRATIONS = {migrations!r}\n\n"
        f"LIBRARY_CATALOGS = {catalogs!r}\n\n"
        f"LIBRARY_CONTENTS = {contents!r}\n",
        encoding="utf-8",
    )
    print("gerado:", out, f"({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
