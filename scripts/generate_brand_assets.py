# SPDX-License-Identifier: MIT
"""Gera derivados otimizados a partir dos originais em assets/brand/original/.

Uso (ferramenta de build, não é dependência de runtime):
    pip install pillow
    python scripts/generate_brand_assets.py

Os originais nunca são modificados; somente redimensionamentos são gerados,
preservando proporções e transparência.
"""

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "assets" / "brand" / "original"
OPTIMIZED = ROOT / "assets" / "brand" / "optimized"


def main() -> None:
    symbol = ORIGINAL / "logo sem tipografia.png"
    full = ORIGINAL / "logo com tipografia.png"
    if not symbol.exists() or not full.exists():
        raise SystemExit("originais não encontrados em assets/brand/original/")
    OPTIMIZED.mkdir(parents=True, exist_ok=True)
    sym = Image.open(symbol)
    ful = Image.open(full)
    sym.resize((512, 512), Image.LANCZOS).save(OPTIMIZED / "logo-sem-tipografia.png", optimize=True)
    ful.resize((1024, 1024), Image.LANCZOS).save(OPTIMIZED / "logo-com-tipografia.png", optimize=True)
    for size in (512, 256, 192, 180, 64, 32):
        sym.resize((size, size), Image.LANCZOS).save(OPTIMIZED / f"icon-{size}.png", optimize=True)
    sym.resize((256, 256), Image.LANCZOS).save(
        OPTIMIZED / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    )
    print("derivados gerados em", OPTIMIZED)


if __name__ == "__main__":
    main()
