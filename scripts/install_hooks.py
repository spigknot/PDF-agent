# -*- coding: utf-8 -*-
"""Configura o Git deste repositorio para usar o diretorio versionado `.githooks/`.

Seguro em hosts Windows onde o ambiente herdado define GIT_CONFIG_COUNT.
Uso: python scripts/install_hooks.py
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    env = dict(os.environ)
    env["GIT_CONFIG_COUNT"] = "0"
    done = subprocess.run(
        ["git", "config", "core.hooksPath", ".githooks"],
        cwd=str(ROOT),
        env=env,
        check=False,
    )
    if done.returncode != 0:
        print(f"FAIL: nao foi possivel configurar core.hooksPath (rc={done.returncode})", file=sys.stderr)
        return done.returncode
    print("Git hooks configured: core.hooksPath = .githooks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
