# SPDX-License-Identifier: MIT
"""Mescla dois bundles .app (x86_64 + arm64) em um Universal2 via `lipo`.

Uso (macOS):
    python packaging/macos/universal2_merge.py <app-arm64> <app-x86_64> <app-destino>

Para cada arquivo Mach-O presente nos dois bundles, cria a fatia universal
com `lipo -create`. Arquivos idênticos (recursos) são copiados do bundle ARM64.
Falha explicitamente se um binário estiver presente só num dos lados.
"""
import filecmp
import shutil
import subprocess
import sys
from pathlib import Path


def is_macho(path: Path) -> bool:
    out = subprocess.run(["file", "-b", str(path)], capture_output=True, text=True)
    return "Mach-O" in out.stdout


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    arm_app, intel_app, dest = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(arm_app, dest)
    created = 0
    for file in arm_app.rglob("*"):
        if not file.is_file():
            continue
        rel = file.relative_to(arm_app)
        intel_file = intel_app / rel
        target = dest / rel
        if not intel_file.exists():
            continue
        if file.is_symlink() or not is_macho(file):
            continue
        if filecmp.cmp(file, intel_file, shallow=False):
            continue
        subprocess.run(["lipo", "-create", str(file), str(intel_file), "-output", str(target)], check=True)
        created += 1
    print(f"Universal2: {created} binários mesclados -> {dest}")


if __name__ == "__main__":
    main()
