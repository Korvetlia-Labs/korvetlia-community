# SPDX-License-Identifier: MIT
"""Gera ODS (principal) e XLSX (intercâmbio) da planilha independente."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spreadsheet.generate import generate  # noqa: E402

if __name__ == "__main__":
    for fmt, path in generate().items():
        print(fmt, path)
