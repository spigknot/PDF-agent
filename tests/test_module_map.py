# -*- coding: utf-8 -*-
"""Contrato de `scripts/check_module_map.py` — gate do mapa e orcamento de contexto.

Testa fixtures isolados em diretorio temporario (sem depender do conteudo do dia
do repo) e valida tambem o repositorio real.

Uso:
  python tests/test_module_map.py
  pytest tests/test_module_map.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_module_map as cm  # noqa: E402


def _git_env() -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_CONFIG_COUNT"] = "0"
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_NAMESPACE"):
        env.pop(key, None)
    return env


def _write(root: Path, rel: str, content: str | bytes) -> Path:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        target.write_bytes(content)
    else:
        target.write_bytes(content.encode("utf-8"))
    return target


def _block(map_name: str = "MODULE-MAP.md", *, pointer: bool = True, pad: int = 0) -> str:
    lines = [
        f"Rotas por tarefa: [Rotas por tarefa]({map_name}#rotas-por-tarefa)."
        if pointer else "Rotas por tarefa: abra o mapa.",
        "1. Leia so o comeco do mapa (tabela de rotas).",
        "2. Abra o arquivo dono e valide a prova.",
    ]
    if pad > 0:
        lines.append("x" * pad)
    return "\n".join([cm.CODE_MAP_BEGIN, *lines, cm.CODE_MAP_END])


def _make_fixture(
    tmp: Path,
    *,
    map_name: str = "MODULE-MAP.md",
    routes: list[tuple[str, str, str, str]] | None = None,
    inventory: list[str] | None = None,
    block_text: str | None = None,
    agents_block: str | None = None,
    agents_eol: str = "\n",
    agents_bom: bool = False,
    ignore_text: str | None = "*.png\n",
    extra_files: dict[str, str | bytes] | None = None,
    init_git: bool = True,
) -> Path:
    repo = tmp / "repo"
    repo.mkdir(parents=True, exist_ok=True)

    base_files = {
        "app.py": "print('app')\n",
        "cli.py": "print('cli')\n",
        "compress.py": "print('compress')\n",
        "progresso.py": "print('progresso')\n",
        "README.md": "# Fixture\n",
        "assets/logo.png": b"\x89PNG\r\n",
        "tests/test_a.py": "assert True\n",
    }
    if extra_files:
        base_files.update(extra_files)
    for rel, content in base_files.items():
        _write(repo, rel, content)

    if ignore_text is not None:
        _write(repo, ".ignore", ignore_text)

    if routes is None:
        routes = [
            ("rota-um", "app, gui", "[app.py](app.py)", "[test_a.py](tests/test_a.py)"),
            ("rota-dois", "cli, comandos", "[cli.py](cli.py)", "[test_a.py](tests/test_a.py)"),
            ("rota-tres", "compress, pdf", "[compress.py](compress.py)", "[test_a.py](tests/test_a.py)"),
            ("rota-quatro", "progresso, janela", "[progresso.py](progresso.py)", "[test_a.py](tests/test_a.py)"),
        ]
    if inventory is None:
        inventory = ["app.py", "cli.py", "compress.py", "progresso.py", "README.md"]
        if ignore_text is not None:
            inventory.append(".ignore")

    blk = _block(map_name) if block_text is None else block_text
    route_lines = [
        "| id | Pedido / sinonimos | Primeiro arquivo | Prova / guia |",
        "|---|---|---|---|",
        *[f"| {a} | {b} | {c} | {d} |" for a, b, c, d in routes],
    ]
    inv_lines = [
        "| Arquivo | Funcao |",
        "|---|---|",
        *[f"| `{p}` | descricao de {p} |" for p in inventory],
    ]
    map_content = "\n".join([
        "# MODULE-MAP Fixture",
        "",
        cm.ROUTES_HEADING,
        "",
        *route_lines,
        "",
        blk,
        "",
        "## 1. Nucleo",
        "",
        *inv_lines,
        "",
    ])
    _write(repo, map_name, map_content)

    a_blk = blk if agents_block is None else agents_block
    agents_raw = f"# AGENTS Fixture{agents_eol}{agents_eol}{a_blk}{agents_eol}{agents_eol}Fim.{agents_eol}"
    if agents_bom:
        agents_raw = "\ufeff" + agents_raw
    _write(repo, "AGENTS.md", agents_raw)

    if init_git:
        subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True, env=_git_env())
    return repo


def test_repo_real_passa():
    res = cm.check_code_map(root=ROOT)
    assert res["ok"], f"Repo real falhou: {res['errors']}"
    assert res["routes"] >= 10
    assert res["scope_files"] >= 30
    assert res["scope_files"] == res["cited"]


def test_fixture_valido_passa():
    with tempfile.TemporaryDirectory(prefix="pdfmap-ok-") as td:
        repo = _make_fixture(Path(td))
        res = cm.check_code_map(root=repo)
        assert res["ok"], res["errors"]
        assert res["routes"] == 4


def test_inventario_reprova_orfao_ausente_e_duplicata():
    with tempfile.TemporaryDirectory(prefix="pdfmap-inv-") as td:
        repo = _make_fixture(
            Path(td),
            inventory=["app.py", "app.py", "cli.py", "compress.py", "README.md", ".ignore", "nao_existe.py"],
        )
        cov = cm.check_map_coverage(root=repo)
        assert not cov["ok"]
        assert "progresso.py" in cov["orphans"]
        assert "nao_existe.py" in cov["missing"]
        assert "app.py" in cov["duplicates"]


def test_rotas_reprovam_id_invalido_duplicado_pipe_e_destino_ruim():
    with tempfile.TemporaryDirectory(prefix="pdfmap-routes-") as td:
        bad_routes = [
            ("Rota_Ruim", "teste", "[app.py](app.py)", "[test_a.py](tests/test_a.py)"),
            ("rota-dup", "um", "[cli.py](cli.py)", "[test_a.py](tests/test_a.py)"),
            ("rota-dup", "dois", "[faltando.py](faltando.py)", "[dir](tests)"),
            ("rota-pipe", "a \\| b", "[app.py](app.py)", "[test_a.py](tests/test_a.py)"),
            ("rota-dest", "ancora e drive", "[app.py](app.py#sec)", "[abs](C:/Windows/win.ini)"),
        ]
        repo = _make_fixture(Path(td), routes=bad_routes)
        res = cm.check_code_map(root=repo)
        assert not res["ok"]
        joined = "\n".join(res["errors"])
        assert "kebab-case" in joined
        assert "id duplicado" in joined
        assert "pipe escapado" in joined
        assert "destino nao existe" in joined
        assert "diretorio" in joined
        assert "destino com ancora" in joined
        assert "destino absoluto (drive)" in joined


def test_sync_preserva_bom_crlf_e_e_idempotente():
    with tempfile.TemporaryDirectory(prefix="pdfmap-sync-") as td:
        stale = "\n".join([cm.CODE_MAP_BEGIN, "bloco antigo", "linha 2", cm.CODE_MAP_END])
        repo = _make_fixture(Path(td), agents_block=stale, agents_eol="\r\n", agents_bom=True)
        before_check = cm.check_code_map(root=repo)
        assert not before_check["ok"]
        assert any("espelho divergente" in e for e in before_check["errors"])

        s1 = cm.sync_code_map(root=repo)
        assert s1["ok"] and s1["written"]
        raw = (repo / "AGENTS.md").read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf")
        assert b"\r\n" in raw
        assert raw.endswith(b"Fim.\r\n")

        s2 = cm.sync_code_map(root=repo)
        assert s2["ok"] and not s2["written"]
        assert cm.check_code_map(root=repo)["ok"]


def test_sync_nao_escreve_quando_ha_erro_de_validacao():
    with tempfile.TemporaryDirectory(prefix="pdfmap-sync-fail-") as td:
        bad_blk = _block(pointer=False)
        stale = "\n".join([cm.CODE_MAP_BEGIN, "original", "linha 2", cm.CODE_MAP_END])
        repo = _make_fixture(Path(td), block_text=bad_blk, agents_block=stale)
        original = (repo / "AGENTS.md").read_bytes()
        res = cm.sync_code_map(root=repo)
        assert not res["ok"] and not res["written"]
        assert (repo / "AGENTS.md").read_bytes() == original


def test_r1_teto_bytes_agents_e_bloco_grande():
    with tempfile.TemporaryDirectory(prefix="pdfmap-r1-") as td:
        big_blk = _block(pad=cm.MAX_BLOCK_CHARS + 50)
        repo = _make_fixture(Path(td), block_text=big_blk, agents_block=big_blk)
        agents = repo / "AGENTS.md"
        agents.write_bytes(agents.read_bytes() + (b"a" * (cm.MAX_AGENTS_BYTES + 10)))
        res = cm.check_code_map(root=repo)
        assert not res["ok"]
        joined = "\n".join(res["errors"])
        assert "teto" in joined
        assert "excede o teto" in joined


def test_r2_r3_r4_ignore_texto_grande_allowlist_e_obsoleto():
    with tempfile.TemporaryDirectory(prefix="pdfmap-ignore-") as td:
        big_code = "# " + ("x" * (cm.LARGE_TEXT_BYTES + 1024)) + "\n"
        # 1) Texto grande sem cobertura no .ignore falha
        repo = _make_fixture(
            Path(td) / "c1",
            extra_files={"compress.py": big_code},
            ignore_text="*.png\n",
        )
        res1 = cm.check_code_map(root=repo)
        assert not res1["ok"]
        assert any("excedem 200 KB" in e for e in res1["errors"])

        # 2) Allowlist explicita `!compress.py` cobre R3 e passa R4
        repo2 = _make_fixture(
            Path(td) / "c2",
            extra_files={"compress.py": big_code},
            ignore_text="*.png\n!compress.py\n",
        )
        res2 = cm.check_code_map(root=repo2)
        assert res2["ok"], res2["errors"]

        # 3) Padrao obsoleto no .ignore falha no R4
        repo3 = _make_fixture(
            Path(td) / "c3",
            ignore_text="*.png\n*.naoexiste\n",
        )
        res3 = cm.check_code_map(root=repo3)
        assert not res3["ok"]
        assert any("padrao obsoleto" in e for e in res3["errors"])


def test_r3_guia_aninhado_e_busca_efetiva_rg():
    with tempfile.TemporaryDirectory(prefix="pdfmap-nested-") as td:
        # Guia aninhado sem ocultar falha
        repo = _make_fixture(
            Path(td) / "n1",
            extra_files={"sub/AGENTS.md": "# aninhado\n"},
            ignore_text="*.png\n",
        )
        res1 = cm.check_code_map(root=repo)
        assert not res1["ok"]
        assert any("guia de agente aninhado" in e for e in res1["errors"])

        # Guia aninhado oculto na raiz passa
        repo2 = _make_fixture(
            Path(td) / "n2",
            extra_files={"sub/AGENTS.md": "# aninhado\n"},
            ignore_text="*.png\nsub/AGENTS.md\n",
        )
        res2 = cm.check_code_map(root=repo2)
        assert res2["ok"], res2["errors"]

        # Raiz oculta mas .ignore filho reabre com `!AGENTS.md` -> reprova via rg
        if shutil.which("rg"):
            repo3 = _make_fixture(
                Path(td) / "n3",
                extra_files={
                    "sub/AGENTS.md": "# aninhado\n",
                    "sub/.ignore": "!AGENTS.md\n",
                },
                ignore_text="*.png\nsub/AGENTS.md\n",
            )
            res3 = cm.check_code_map(root=repo3)
            assert not res3["ok"]
            assert any("busca efetiva" in e for e in res3["errors"])


def test_sem_git_falha_fechado():
    with tempfile.TemporaryDirectory(prefix="pdfmap-nogit-") as td:
        repo = _make_fixture(Path(td), init_git=False)
        res = cm.check_code_map(root=repo)
        assert not res["ok"]
        assert any("git ls-files falhou" in e for e in res["errors"])


def main() -> int:
    tests = [
        test_repo_real_passa,
        test_fixture_valido_passa,
        test_inventario_reprova_orfao_ausente_e_duplicata,
        test_rotas_reprovam_id_invalido_duplicado_pipe_e_destino_ruim,
        test_sync_preserva_bom_crlf_e_e_idempotente,
        test_sync_nao_escreve_quando_ha_erro_de_validacao,
        test_r1_teto_bytes_agents_e_bloco_grande,
        test_r2_r3_r4_ignore_texto_grande_allowlist_e_obsoleto,
        test_r3_guia_aninhado_e_busca_efetiva_rg,
        test_sem_git_falha_fechado,
    ]
    for fn in tests:
        fn()
    print(f"TUDO OK ({len(tests)} testes de contrato do MODULE-MAP.md)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
