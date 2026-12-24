# SPDX-License-Identifier: MIT
"""Mescla dois bundles .app (x86_64 + arm64) em um Universal2 via `lipo`.

Uso (macOS):
    python packaging/macos/universal2_merge.py <app-arm64> <app-x86_64> <app-destino>

Para cada arquivo Mach-O presente nos dois bundles, cria a fatia universal
com `lipo -create`. Arquivos idênticos (recursos) são copiados do bundle ARM64.
Falha explicitamente se um binário estiver presente só num dos lados e, ao
final, verifica com `lipo -archs` que TODO Mach-O do bundle resultante contém
arm64 e x86_64 (não basta o executável principal).
"""

import filecmp
import shutil
import subprocess
import sys
from pathlib import Path

WANTED = {"arm64", "x86_64"}


def is_macho(path: Path) -> bool:
    out = subprocess.run(["file", "-b", str(path)], capture_output=True, text=True)
    return "Mach-O" in out.stdout


def archs(path: Path) -> set[str]:
    out = subprocess.run(["lipo", "-archs", str(path)], capture_output=True, text=True)
    return set(out.stdout.split())


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    arm_app, intel_app, dest = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(arm_app, dest, symlinks=True)
    created = 0
    missing = []
    for file in arm_app.rglob("*"):
        if not file.is_file() or file.is_symlink():
            continue
        rel = file.relative_to(arm_app)
        intel_file = intel_app / rel
        target = dest / rel
        if not intel_file.exists():
            if is_macho(file):
                missing.append(f"ausente no bundle Intel: {rel}")
            continue
        if not is_macho(file):
            continue
        if filecmp.cmp(file, intel_file, shallow=False):
            continue
        subprocess.run(["lipo", "-create", str(file), str(intel_file), "-output", str(target)], check=True)
        created += 1
    for file in intel_app.rglob("*"):
        if file.is_file() and not file.is_symlink() and not (arm_app / file.relative_to(intel_app)).exists() and is_macho(file):
            missing.append(f"ausente no bundle ARM64: {file.relative_to(intel_app)}")
    if missing:
        raise SystemExit("Universal2 abortado:\n  " + "\n  ".join(missing))
    incomplete = []
    total = 0
    for file in dest.rglob("*"):
        if file.is_file() and not file.is_symlink() and is_macho(file):
            total += 1
            found = archs(file)
            if not WANTED <= found:
                incomplete.append(f"{file.relative_to(dest)}: {sorted(found)}")
    if incomplete:
        raise SystemExit("Universal2 incompleto (binários sem as duas fatias):\n  " + "\n  ".join(incomplete))
    print(f"Universal2: {created} binários mesclados, {total} Mach-O verificados com arm64+x86_64 -> {dest}")


if __name__ == "__main__":
    main()
