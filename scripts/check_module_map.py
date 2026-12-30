# -*- coding: utf-8 -*-
"""Gate unico do mapa do codigo (MODULE-MAP.md) e espelho no AGENTS.md.

Reune os dois gates com parsers separados, seguindo o padrao do spig-dsh-toolkit:
  1. INVENTARIO 1:1 (`check_map_coverage`):
     - ORPHAN   : arquivo em escopo sem linha nas tabelas de inventario;
     - MISSING  : caminho citado na 1a coluna que nao existe no repo;
     - DUPLICATE: mesmo caminho canonico citado em duas linhas de inventario.
     Comparacao exata de conjuntos (sem inferencia por basename).
  2. ROTAS + BLOCO CURADO + ORCAMENTO DE CONTEXTO (`check_code_map` / `sync_code_map`):
     - tabela `## Rotas por tarefa` com 4 colunas, IDs kebab-case ASCII unicos,
       sem `|` escapado, minimo de rotas, >= 1 link Markdown relativo por celula
       de arquivo e prova/guia, apontando para arquivos reais no repo;
     - bloco curado entre `<!-- code-map:begin -->` e `<!-- code-map:end -->`
       (linhas isoladas, <= 900 chars, >= 2 linhas uteis, aponta para
       `(MODULE-MAP.md#rotas-por-tarefa)`, sem data/hash/caminho absoluto),
       espelhado verbatim no `AGENTS.md`;
     - `--sync` reescreve SO esse bloco no `AGENTS.md`, preservando BOM, EOL,
       prefixo e sufixo byte a byte, de forma idempotente e fail-closed;
     - R1: `AGENTS.md` <= 5000 bytes UTF-8;
     - R2: `.ignore` obrigatorio na raiz e visivel no repo;
     - R3: texto >= 200 KiB coberto pelo `.ignore` (ignorado ou allowlist `!`),
       e guias aninhados (`AGENTS.md`/`CLAUDE.md` fora da raiz) efetivamente
       ocultos inclusive na busca efetiva (`rg --files`, fail-closed);
     - R4: nenhum padrao obsoleto no `.ignore` (avaliado via `git check-ignore`
       num repo scratch, sem reimplementar glob).

Uso:
  python scripts/check_module_map.py [--check|--sync] [--quiet] [--root=<repo>] [--map=<arquivo>]
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

DEFAULT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MAP_NAME = "MODULE-MAP.md"
AGENTS_FILE = "AGENTS.md"
IGNORE_FILE = ".ignore"

CODE_MAP_BEGIN = "<!-- code-map:begin -->"
CODE_MAP_END = "<!-- code-map:end -->"
ROUTES_HEADING = "## Rotas por tarefa"

MAX_BLOCK_CHARS = 900
MIN_ROUTES = 4
MAX_AGENTS_BYTES = 5000
LARGE_TEXT_BYTES = 200 * 1024

TEXT_EXTENSIONS = frozenset({
    ".py", ".pyi", ".md", ".txt", ".json", ".jsonl", ".yaml", ".yml",
    ".toml", ".ini", ".cfg", ".csv", ".tsv", ".html", ".css", ".js",
    ".mjs", ".cjs", ".ts", ".ps1", ".bat", ".cmd", ".sh", ".iss",
    ".spec", ".sql", ".xml", ".log", ".map",
})

ROOT_SCOPE_FILES = frozenset({
    "CompressPDF.bat",
    "README.md",
    "UPDATE.md",
    "requirements.txt",
    "requirements-release.txt",
    ".ignore",
})

SCOPED_PREFIXES = (
    "commands/",
    "updater/",
    "scripts/",
    "tools/",
    "instalador/",
    "release/",
    ".githooks/",
)

# Notas historicas de releases publicadas (docs/RELEASE-1.x.y.md) sao excecao
# documentada fora do inventario 1:1; docs/RELEASE-TEMPLATE.md entra no escopo.
HISTORICAL_RELEASE_DOC = re.compile(r"^docs/RELEASE-\d+\.\d+\.\d+\.md$")

ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK_PATTERN = re.compile(r"\[[^\]]*\]\(([^)]*)\)")
NESTED_AGENT_FILE = re.compile(r"(^|/)(AGENTS|CLAUDE)\.md$", re.IGNORECASE)
VOLATILE_PATTERNS = (
    re.compile(r"\b\d{2}/\d{2}/\d{4}\b"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"sha256|md5", re.IGNORECASE),
    re.compile(r"\b[A-Za-z]:[\\/]"),
)

REPO_PATH_TOKEN = re.compile(
    r"^(?:"
    r"(?:commands|updater|scripts|tools|instalador|release|docs|tests|\.githooks)/[\w./-]+"
    r"|[\w.-]+\.(?:py|bat|cmd|md|txt|json|iss)"
    r"|\.ignore"
    r")$"
)


def _repo_git_env() -> dict[str, str]:
    """Ambiente limpo para git de inspecao.

    Descarta GIT_DIR e correlatos exportados por hooks de pre-commit/worktree,
    e fixa GIT_CONFIG_COUNT=0 para nao quebrar em hosts Windows.
    """
    env = dict(os.environ)
    env["GIT_CONFIG_COUNT"] = "0"
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_NAMESPACE"):
        env.pop(key, None)
    return env


def _normalize_repo_path(rel: str) -> str:
    text = rel.replace("\\", "/")
    if text.startswith("./"):
        text = text[2:]
    return text


def _read_text(path: Path) -> tuple[str | None, str | None]:
    try:
        return path.read_bytes().decode("utf-8"), None
    except OSError as exc:
        return None, f"nao foi possivel ler {path}: {exc}"
    except UnicodeDecodeError as exc:
        return None, f"UTF-8 invalido em {path}: {exc}"


def read_repo_files(root: Path) -> list[str] | None:
    """Lista arquivos rastreados + novos nao ignorados existentes no disco.

    Falha fechado (retorna None) sem Git — nunca adivinha o escopo.
    """
    try:
        done = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=str(root),
            capture_output=True,
            check=False,
            env=_repo_git_env(),
        )
    except OSError:
        return None
    if done.returncode != 0:
        return None
    files: list[str] = []
    for raw in done.stdout.split(b"\x00"):
        entry = raw.decode("utf-8", "replace").strip()
        if not entry:
            continue
        rel = _normalize_repo_path(entry)
        if (root / rel).is_file():
            files.append(rel)
    return sorted(set(files))


def in_scope(rel: str) -> bool:
    """Define se um arquivo rastreado exige linha 1:1 no inventario do mapa."""
    norm = _normalize_repo_path(rel)
    if norm in (DEFAULT_MAP_NAME, AGENTS_FILE, ".gitignore"):
        return False
    if norm.startswith(("assets/", "docs/img/", "tests/")):
        return False
    if HISTORICAL_RELEASE_DOC.match(norm):
        return False
    if norm in ROOT_SCOPE_FILES:
        return True
    if "/" not in norm and norm.endswith(".py"):
        return True
    if norm.startswith(SCOPED_PREFIXES):
        return True
    if norm.startswith("docs/") and norm.endswith(".md"):
        return True
    return False


# ---------------------------------------------------------------------------
# Linhas e marcadores (preservacao byte a byte de BOM/EOL)
# ---------------------------------------------------------------------------

def _scan_lines(text: str) -> list[dict]:
    lines: list[dict] = []
    start = 0
    length = len(text)
    while start <= length:
        nl = text.find("\n", start)
        content_end = length if nl == -1 else nl
        content = text[start:content_end]
        eol = "" if nl == -1 else ("\r\n" if content.endswith("\r") else "\n")
        if content.endswith("\r"):
            content = content[:-1]
        end = length if nl == -1 else nl + 1
        lines.append({"text": content, "start": start, "end": end, "eol": eol})
        if nl == -1:
            break
        start = nl + 1
    return lines


def _normalize_block(content: str) -> str:
    normalized = "\n".join(
        re.sub(r"[ \t]+$", "", line)
        for line in re.split(r"\r?\n", content)
    )
    return re.sub(r"\n+$", "", normalized)


def _marker_scan(text: str) -> dict:
    lines = _scan_lines(text)
    begins = []
    ends = []
    for idx, line in enumerate(lines):
        clean = line["text"].lstrip("\ufeff")
        if clean == CODE_MAP_BEGIN:
            begins.append((idx, line))
        elif clean == CODE_MAP_END:
            ends.append((idx, line))
    return {"lines": lines, "begin": begins, "end": ends}


def _block_of(scan: dict, label: str) -> dict:
    errors: list[str] = []
    if len(scan["begin"]) == 0:
        errors.append(f"{label}: marcador ausente {CODE_MAP_BEGIN}")
    if len(scan["end"]) == 0:
        errors.append(f"{label}: marcador ausente {CODE_MAP_END}")
    if len(scan["begin"]) > 1:
        errors.append(f"{label}: marcador duplicado {CODE_MAP_BEGIN} ({len(scan['begin'])}x)")
    if len(scan["end"]) > 1:
        errors.append(f"{label}: marcador duplicado {CODE_MAP_END} ({len(scan['end'])}x)")
    if errors:
        return {"errors": errors}
    begin_idx, begin_line = scan["begin"][0]
    end_idx, end_line = scan["end"][0]
    if begin_line["start"] > end_line["start"]:
        return {"errors": [f"{label}: marcadores invertidos ({CODE_MAP_END} antes de {CODE_MAP_BEGIN})"]}
    content = "\n".join(line["text"] for line in scan["lines"][begin_idx + 1:end_idx])
    return {
        "begin_idx": begin_idx,
        "end_idx": end_idx,
        "begin_line": begin_line,
        "end_line": end_line,
        "content": content,
    }


# ---------------------------------------------------------------------------
# Gate 1: inventario 1:1 (set comparison de paths canonicos na 1a coluna)
# ---------------------------------------------------------------------------

def _inventory_first_column_cells(map_text: str) -> list[str]:
    """Extrai a 1a coluna das tabelas de inventario (ignora Rotas e secao informativa)."""
    cells: list[str] = []
    in_routes = False
    in_informative = False
    for line in map_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            heading = stripped.lower()
            in_routes = (stripped == ROUTES_HEADING)
            in_informative = ("informativa" in heading or "delta" in heading)
            continue
        if in_routes or in_informative:
            continue
        if not stripped.startswith("|"):
            continue
        parts = stripped.split("|")
        first = parts[1].strip() if len(parts) > 1 else ""
        if not first or re.fullmatch(r":?-{2,}:?", first):
            continue
        if re.fullmatch(r"(?:Arquivo|id|Área|Area|Item|Camada|Variável|Variavel|Métrica|Metrica)", first, re.IGNORECASE):
            continue
        cells.append(first)
    return cells


def cited_paths(first_cell: str) -> list[str]:
    """Caminhos canonicos citados em backticks na 1a coluna de uma linha de inventario."""
    paths: list[str] = []
    for match in re.finditer(r"`([^`]+)`", first_cell):
        raw = match.group(1).strip()
        if REPO_PATH_TOKEN.match(raw):
            paths.append(_normalize_repo_path(raw))
    return paths


def check_map_coverage(
    *,
    root: Path | str = DEFAULT_ROOT,
    map_name: str = DEFAULT_MAP_NAME,
    map_text: str | None = None,
    files: list[str] | None = None,
) -> dict:
    """Valida cobertura 1:1 do inventario (sem orfaos, sem faltantes, sem duplicatas)."""
    resolved_root = Path(root).resolve()
    errors: list[str] = []
    if map_text is None:
        map_text, read_err = _read_text(resolved_root / map_name)
        if read_err:
            return {"ok": False, "errors": [read_err], "scope_files": 0, "cited": 0, "orphans": [], "missing": [], "duplicates": []}

    repo_files = [_normalize_repo_path(f) for f in files] if files is not None else read_repo_files(resolved_root)
    if repo_files is None:
        return {
            "ok": False,
            "errors": ["lista de arquivos do repo indisponivel: git ls-files falhou (gate falha fechado)"],
            "scope_files": 0,
            "cited": 0,
            "orphans": [],
            "missing": [],
            "duplicates": [],
        }

    scope = sorted(f for f in repo_files if in_scope(f))
    repo_set = set(repo_files)
    cited: set[str] = set()
    duplicates: list[str] = []
    missing: list[str] = []

    for first in _inventory_first_column_cells(map_text):
        for rel in cited_paths(first):
            if rel in cited:
                duplicates.append(rel)
            cited.add(rel)
            if not (resolved_root / rel).is_file() or rel not in repo_set:
                missing.append(rel)

    for rel in sorted(set(missing)):
        errors.append(f"ausente: {map_name} cita {rel}, que nao existe no repo")

    orphans = [f for f in scope if f not in cited]
    if orphans:
        errors.append(f"fontes orfas sem linha no inventario ({len(orphans)}): " + ", ".join(orphans))

    unique_dups = sorted(set(duplicates))
    if unique_dups:
        errors.append(f"linhas duplicadas no inventario ({len(unique_dups)}): " + ", ".join(unique_dups))

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "scope_files": len(scope),
        "cited": len(cited),
        "orphans": orphans,
        "missing": sorted(set(missing)),
        "duplicates": unique_dups,
    }


# ---------------------------------------------------------------------------
# Gate 2: rotas por tarefa + bloco curado + espelho + orcamento de contexto
# ---------------------------------------------------------------------------

def _split_row(line: str) -> list[str]:
    inner = line.strip()
    if inner.startswith("|"):
        inner = inner[1:]
    if inner.endswith("|"):
        inner = inner[:-1]
    return [cell.strip() for cell in inner.split("|")]


def _extract_links(cell: str) -> list[str]:
    return [m.group(1).strip() for m in LINK_PATTERN.finditer(cell)]


def _destination_error(root: Path, dest: str, repo_files: set[str]) -> str | None:
    if dest == "":
        return "link com destino vazio"
    if re.match(r"^[A-Za-z]:[\\/]", dest):
        return f"destino absoluto (drive): {dest}"
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", dest):
        return f"destino com esquema/URL: {dest}"
    if dest.startswith(("/", "\\")):
        return f"destino absoluto: {dest}"
    if "#" in dest:
        return f"destino com ancora: {dest}"
    if re.search(r"\s", dest):
        return f"destino com espaco: {dest}"
    if "\\" in dest:
        return f"destino com separador Windows: {dest}"
    rel = dest[2:] if dest.startswith("./") else dest
    pure = PurePosixPath(rel)
    if ".." in pure.parts:
        return f"destino fora do repo: {dest}"
    absolute = (root / pure).resolve()
    try:
        from_root = _normalize_repo_path(str(absolute.relative_to(root.resolve())))
    except ValueError:
        return f"destino fora do repo: {dest}"
    if not from_root:
        return f"destino fora do repo: {dest}"
    if not absolute.exists():
        return f"destino nao existe: {dest}"
    if absolute.is_dir():
        return f"destino e diretorio, precisa ser arquivo: {dest}"
    if from_root not in repo_files:
        return f"destino nao esta no repo rastreado: {dest}"
    return None


def _parse_routes(map_text: str, root: Path, repo_files: set[str]) -> tuple[list[str], int]:
    errors: list[str] = []
    lines = _scan_lines(map_text)
    heading_idx = next((i for i, l in enumerate(lines) if l["text"].rstrip() == ROUTES_HEADING), -1)
    if heading_idx == -1:
        return [f'tabela de rotas: heading ausente "{ROUTES_HEADING}"'], 0

    idx = heading_idx + 1
    while idx < len(lines) and not lines[idx]["text"].lstrip().startswith("|") and not lines[idx]["text"].startswith("## "):
        idx += 1
    table: list[str] = []
    while idx < len(lines) and lines[idx]["text"].lstrip().startswith("|"):
        table.append(lines[idx]["text"])
        idx += 1
    if not table:
        return ['tabela de rotas ausente sob "## Rotas por tarefa"'], 0

    for line in table:
        if "\\|" in line:
            errors.append(f"tabela de rotas: pipe escapado (\\|) nao e permitido: {line.strip()}")

    header = _split_row(table[0])
    if len(header) != 4:
        errors.append(
            f"tabela de rotas: cabecalho espera 4 colunas (id | pedido/sinonimos | primeiro arquivo | prova/guia), achei {len(header)}"
        )
    separator = table[1] if len(table) > 1 else ""
    if not re.match(r"^\s*\|(\s*:?-{3,}:?\s*\|)+\s*$", separator):
        errors.append("tabela de rotas: linha separadora do cabecalho ausente ou invalida")

    rows = table[1 if separator == "" else 2:]
    seen: set[str] = set()
    for line in rows:
        cells = _split_row(line)
        if len(cells) != 4:
            errors.append(f"tabela de rotas: linha com {len(cells)} colunas (esperado 4): {line.strip()}")
            continue
        route_id, intent, first_file, proof = cells
        if "`" in route_id:
            errors.append(f"tabela de rotas: id com crase: {route_id}")
        elif not ID_PATTERN.match(route_id):
            errors.append(f"tabela de rotas: id fora do kebab-case ASCII: {route_id}")
        if route_id in seen:
            errors.append(f"tabela de rotas: id duplicado: {route_id}")
        else:
            seen.add(route_id)
        if not intent:
            errors.append(f"tabela de rotas: {route_id}: coluna de intencao/sinonimos vazia")
        for label, cell in (("primeiro arquivo", first_file), ("prova/guia", proof)):
            links = _extract_links(cell)
            if not links:
                errors.append(f'tabela de rotas: {route_id}: celula "{label}" sem link Markdown relativo')
                continue
            for dest in links:
                problem = _destination_error(root, dest, repo_files)
                if problem:
                    errors.append(f"tabela de rotas: {route_id}: {problem}")

    if len(rows) < MIN_ROUTES:
        errors.append(f"tabela de rotas: {len(rows)} rota(s), minimo util e {MIN_ROUTES}")
    return errors, len(rows)


def _ignore_patterns(text: str) -> list[dict]:
    patterns: list[dict] = []
    for index, line in enumerate(_scan_lines(text)):
        raw = line["text"].rstrip()
        if raw.strip() == "" or raw.lstrip().startswith("#"):
            continue
        patterns.append({
            "line": line["text"],
            "line_number": index + 1,
            "pattern": raw,
            "negated": raw.startswith("!"),
        })
    return patterns


def _check_ignore(cwd: Path, excludes_file: Path, paths: list[str]) -> dict[str, dict] | None:
    if not paths:
        return {}
    payload = ("\x00".join(paths) + "\x00").encode("utf-8")
    try:
        done = subprocess.run(
            [
                "git", "-c", f"core.excludesFile={excludes_file.resolve()}",
                "check-ignore", "--no-index", "-v", "--stdin", "-z",
            ],
            cwd=str(cwd),
            input=payload,
            capture_output=True,
            check=False,
            env=_repo_git_env(),
        )
    except OSError:
        return None
    if done.returncode == 1:
        return {}
    if done.returncode != 0:
        return None
    fields = done.stdout.decode("utf-8", "replace").split("\x00")
    matches: dict[str, dict] = {}
    for i in range(0, len(fields) - 3, 4):
        source, line_num, pattern, path = fields[i:i + 4]
        if not path:
            continue
        matches[_normalize_repo_path(path)] = {
            "source": _normalize_repo_path(source),
            "line_number": int(line_num) if line_num.isdigit() else 0,
            "pattern": pattern,
            "negated": pattern.startswith("!"),
        }
    return matches


def _rg_effective_files(root: Path) -> set[str] | None:
    creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    kwargs = {"creationflags": creation} if creation else {}
    try:
        done = subprocess.run(
            ["rg", "--no-config", "--no-ignore-global", "--no-ignore-parent", "--files", "-0"],
            cwd=str(root),
            capture_output=True,
            check=False,
            env=_repo_git_env(),
            **kwargs,
        )
    except OSError:
        return None
    if done.returncode not in (0, 1):
        return None
    files: set[str] = set()
    for raw in done.stdout.split(b"\x00"):
        if not raw:
            continue
        files.add(_normalize_repo_path(raw.decode("utf-8", "replace")))
    return files


def _check_ignore_budget(root: Path, repo_files: list[str]) -> list[str]:
    errors: list[str] = []
    repo_set = {_normalize_repo_path(f) for f in repo_files}
    existing: list[tuple[str, int]] = []
    for rel in sorted(repo_set):
        p = root / rel
        if p.is_file():
            existing.append((rel, p.stat().st_size))

    ignore_path = root / IGNORE_FILE
    ignore_text, read_err = _read_text(ignore_path)
    if read_err:
        errors.append(
            f"{IGNORE_FILE}: ausente na raiz — crie-o (texto grande e guia aninhado precisam ficar fora da busca textual)"
        )
        return errors
    if IGNORE_FILE not in repo_set:
        errors.append(
            f"{IGNORE_FILE}: fora da listagem do repo (rastreado ou untracked nao-ignorado) — o gate precisa ve-lo versionado"
        )

    patterns = _ignore_patterns(ignore_text)
    ignore_source = _normalize_repo_path(str(ignore_path.resolve()))
    existing_paths = [rel for rel, _ in existing]

    # Isolar em repo scratch para que o .gitignore do repo nao mascare matches do .ignore.
    scratch_root = Path(tempfile.mkdtemp(prefix="pdfagent-code-map-"))
    try:
        init_done = subprocess.run(
            ["git", "init", "-q"],
            cwd=str(scratch_root),
            capture_output=True,
            check=False,
            env=_repo_git_env(),
        )
        if init_done.returncode != 0:
            errors.append(f"{IGNORE_FILE}: git init scratch falhou (gate falha fechado)")
            return errors

        matches = _check_ignore(scratch_root, ignore_path, existing_paths)
        if matches is None:
            errors.append(f"{IGNORE_FILE}: git check-ignore falhou (gate falha fechado)")
            return errors

        def covered_by_ignore(rel: str) -> bool:
            m = matches.get(rel)
            return bool(m) and m["source"].casefold() == ignore_source.casefold()

        def hidden_by_ignore(rel: str) -> bool:
            m = matches.get(rel)
            return bool(m) and m["source"].casefold() == ignore_source.casefold() and not m["negated"]

        # R3 — texto grande precisa estar coberto pelo .ignore (ignorado ou allowlist `!`).
        for rel, size in existing:
            if size < LARGE_TEXT_BYTES:
                continue
            if Path(rel).suffix.lower() not in TEXT_EXTENSIONS:
                continue
            if covered_by_ignore(rel):
                continue
            errors.append(
                f"{rel}: {size} bytes de texto excedem 200 KB e nao esta coberto pelo {IGNORE_FILE} "
                f"— adicione um padrao, ou a linha !{rel} se for fonte editada a mao"
            )

        # R3 — guias aninhados (AGENTS.md/CLAUDE.md fora da raiz) efetivamente ocultos.
        nested_candidates = [
            rel for rel in existing_paths
            if rel.casefold() != AGENTS_FILE.casefold() and NESTED_AGENT_FILE.search(rel)
        ]
        for rel in nested_candidates:
            if not hidden_by_ignore(rel):
                errors.append(
                    f"{rel}: guia de agente aninhado precisa ficar fora da busca — adicione o caminho ao {IGNORE_FILE}"
                )

        # R3 — busca efetiva com rg quando ha guias candidatos (filho com `!` vence a raiz).
        if nested_candidates:
            effective = _rg_effective_files(root)
            if effective is None:
                errors.append(
                    f"{IGNORE_FILE}: rg --files falhou — sem busca efetiva nao ha como validar ocultacao de guia aninhado (fail-closed)"
                )
            else:
                for rel in nested_candidates:
                    if hidden_by_ignore(rel) and rel in effective:
                        errors.append(
                            f"{rel}: guia de agente aninhado visivel na busca efetiva (rg --files lista) "
                            f"— .ignore da subpasta reabre o que a raiz oculta"
                        )

        # R4 — nenhum padrao obsoleto no .ignore (cada linha avaliada isoladamente).
        probe_paths = [rel for rel in existing_paths if rel != IGNORE_FILE]
        for entry in patterns:
            probe_file = scratch_root / f"probe_{entry['line_number']}.ignore"
            probe_file.write_text(entry["pattern"] + "\n", encoding="utf-8")
            probe = _check_ignore(scratch_root, probe_file, probe_paths)
            if probe is None:
                errors.append(f'{IGNORE_FILE}: git check-ignore falhou ao validar "{entry["pattern"]}"')
                return errors
            probe_src = _normalize_repo_path(str(probe_file.resolve()))
            hits = [p for p, m in probe.items() if m["source"].casefold() == probe_src.casefold()]
            if not hits:
                errors.append(
                    f'{IGNORE_FILE}:{entry["line_number"]}: padrao obsoleto "{entry["pattern"]}" '
                    f"nao casa nenhum arquivo existente — remova ou corrija a linha"
                )
    finally:
        shutil.rmtree(scratch_root, ignore_errors=True)

    return errors


def _validate_code_map(
    *,
    root: Path,
    map_name: str,
    map_text: str,
    agents_text: str,
    repo_files: list[str] | None,
) -> dict:
    errors: list[str] = []
    if repo_files is None:
        return {
            "errors": ["lista de arquivos do repo indisponivel: git ls-files falhou (gate falha fechado)"],
            "routes": 0,
            "block_chars": 0,
        }
    tracked = {_normalize_repo_path(f) for f in repo_files}
    map_scan = _marker_scan(map_text)
    agents_scan = _marker_scan(agents_text)

    map_block = _block_of(map_scan, map_name)
    errors.extend(map_block.get("errors", []))
    agents_block = _block_of(agents_scan, AGENTS_FILE)
    errors.extend(agents_block.get("errors", []))

    block_chars = 0
    if "content" in map_block:
        content = _normalize_block(map_block["content"])
        block_chars = len(content)
        if block_chars > MAX_BLOCK_CHARS:
            errors.append(f"{map_name}: bloco curado tem {block_chars} caracteres entre marcadores (teto {MAX_BLOCK_CHARS})")
        useful_lines = [line for line in content.split("\n") if line.strip()]
        if len(useful_lines) < 2:
            errors.append(f"{map_name}: bloco curado curto demais (minimo de 2 linhas uteis)")
        pointer = f"({map_name}#rotas-por-tarefa)"
        if pointer not in content:
            errors.append(f"{map_name}: bloco curado nao aponta para {pointer}")
        for pat in VOLATILE_PATTERNS:
            if pat.search(content):
                errors.append(f"{map_name}: bloco curado contem dado volatil ({pat.pattern}) — mantenha sem data, hash ou drive")

    route_errors, routes_count = _parse_routes(map_text, root, tracked)
    errors.extend(route_errors)

    # R1 — orcamento de contexto do guia raiz.
    agents_bytes = len(agents_text.encode("utf-8"))
    if agents_bytes > MAX_AGENTS_BYTES:
        errors.append(
            f"{AGENTS_FILE}: {agents_bytes} bytes UTF-8 excede o teto de {MAX_AGENTS_BYTES} "
            f"— mova secoes para docs/ e deixe ponteiro (o guia entra em toda sessao)"
        )

    # R2/R3/R4 — busca textual.
    errors.extend(_check_ignore_budget(root, repo_files))

    if "content" in map_block and "content" in agents_block:
        if _normalize_block(map_block["content"]) != _normalize_block(agents_block["content"]):
            errors.append(f"{AGENTS_FILE}: espelho divergente do bloco de {map_name} (rode --sync)")

    return {"errors": errors, "routes": routes_count, "block_chars": block_chars}


def check_code_map(
    *,
    root: Path | str = DEFAULT_ROOT,
    map_name: str = DEFAULT_MAP_NAME,
    list_repo_files: list[str] | None = None,
    check_inventory: bool = True,
) -> dict:
    """Verificacao somente-leitura completa (rotas + bloco + espelho + contexto + inventario)."""
    resolved_root = Path(root).resolve()
    map_text, map_err = _read_text(resolved_root / map_name)
    if map_err:
        return {"ok": False, "errors": [map_err], "map_name": map_name}
    agents_text, agents_err = _read_text(resolved_root / AGENTS_FILE)
    if agents_err:
        return {"ok": False, "errors": [agents_err], "map_name": map_name}

    repo_files = (
        [_normalize_repo_path(f) for f in list_repo_files]
        if list_repo_files is not None
        else read_repo_files(resolved_root)
    )
    result = _validate_code_map(
        root=resolved_root,
        map_name=map_name,
        map_text=map_text,
        agents_text=agents_text,
        repo_files=repo_files,
    )
    errors = list(result["errors"])
    inv = None
    if check_inventory:
        inv = check_map_coverage(
            root=resolved_root,
            map_name=map_name,
            map_text=map_text,
            files=repo_files,
        )
        errors.extend(inv["errors"])
    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "map_name": map_name,
        "routes": result["routes"],
        "block_chars": result["block_chars"],
        "scope_files": inv["scope_files"] if inv else 0,
        "cited": inv["cited"] if inv else 0,
    }


def sync_code_map(
    *,
    root: Path | str = DEFAULT_ROOT,
    map_name: str = DEFAULT_MAP_NAME,
    list_repo_files: list[str] | None = None,
    check_inventory: bool = True,
) -> dict:
    """Espelha o bloco curado do mapa no AGENTS.md.

    Valida antes; nao escreve nada se houver erro bloqueante ou marcador invalido.
    Preserva BOM, EOL real e todo o conteudo fora dos marcadores byte a byte.
    """
    resolved_root = Path(root).resolve()
    map_text, map_err = _read_text(resolved_root / map_name)
    if map_err:
        return {"ok": False, "written": False, "errors": [map_err], "map_name": map_name}
    agents_path = resolved_root / AGENTS_FILE
    agents_text, agents_err = _read_text(agents_path)
    if agents_err:
        return {"ok": False, "written": False, "errors": [agents_err], "map_name": map_name}

    repo_files = (
        [_normalize_repo_path(f) for f in list_repo_files]
        if list_repo_files is not None
        else read_repo_files(resolved_root)
    )
    checked = _validate_code_map(
        root=resolved_root,
        map_name=map_name,
        map_text=map_text,
        agents_text=agents_text,
        repo_files=repo_files,
    )
    blocking = [err for err in checked["errors"] if "espelho divergente" not in err]
    if check_inventory:
        inv = check_map_coverage(
            root=resolved_root,
            map_name=map_name,
            map_text=map_text,
            files=repo_files,
        )
        blocking.extend(inv["errors"])
    if blocking:
        return {"ok": False, "written": False, "errors": blocking, "map_name": map_name}

    map_scan = _marker_scan(map_text)
    map_block = _block_of(map_scan, map_name)
    agents_scan = _marker_scan(agents_text)
    agents_block = _block_of(agents_scan, AGENTS_FILE)
    if "errors" in map_block or "errors" in agents_block:
        return {
            "ok": False,
            "written": False,
            "errors": map_block.get("errors", []) + agents_block.get("errors", []),
            "map_name": map_name,
        }

    eol = "\r\n" if "\r\n" in agents_text else "\n"
    block_lines = [
        line["text"]
        for line in map_scan["lines"][map_block["begin_idx"]:map_block["end_idx"] + 1]
    ]
    replacement = eol.join(block_lines)
    begin_start = agents_block["begin_line"]["start"]
    # Se o marcador inicial estiver na 1a linha com BOM, preserve o BOM no prefixo.
    if agents_text[begin_start:begin_start + 1] == "\ufeff":
        begin_start += 1
    end_offset = agents_block["end_line"]["start"] + len(agents_block["end_line"]["text"])
    output = agents_text[:begin_start] + replacement + agents_text[end_offset:]

    after = _validate_code_map(
        root=resolved_root,
        map_name=map_name,
        map_text=map_text,
        agents_text=output,
        repo_files=repo_files,
    )
    if after["errors"]:
        return {"ok": False, "written": False, "errors": after["errors"], "map_name": map_name}

    if output == agents_text:
        return {
            "ok": True,
            "written": False,
            "errors": [],
            "map_name": map_name,
            "routes": after["routes"],
            "block_chars": after["block_chars"],
        }

    agents_path.write_bytes(output.encode("utf-8"))
    return {
        "ok": True,
        "written": True,
        "errors": [],
        "map_name": map_name,
        "routes": after["routes"],
        "block_chars": after["block_chars"],
    }


def _parse_cli(argv: list[str]) -> dict:
    opts: dict = {"mode": "check", "quiet": False, "root": DEFAULT_ROOT, "map_name": DEFAULT_MAP_NAME}
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--check":
            opts["mode"] = "check"
        elif arg == "--sync":
            opts["mode"] = "sync"
        elif arg == "--quiet":
            opts["quiet"] = True
        elif arg in ("-h", "--help"):
            opts["mode"] = "help"
        elif arg.startswith("--root="):
            opts["root"] = Path(arg[len("--root="):])
        elif arg == "--root":
            if i + 1 >= len(argv):
                return {"error": "--root exige um caminho"}
            i += 1
            opts["root"] = Path(argv[i])
        elif arg.startswith("--map="):
            opts["map_name"] = arg[len("--map="):]
        elif arg == "--map":
            if i + 1 >= len(argv):
                return {"error": "--map exige um nome de arquivo"}
            i += 1
            opts["map_name"] = argv[i]
        else:
            return {"error": f"argumento nao reconhecido: {arg}"}
        i += 1
    return opts


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    opts = _parse_cli(sys.argv[1:] if argv is None else argv)
    if "error" in opts:
        print(
            f"check_module_map: {opts['error']}\n"
            "uso: python scripts/check_module_map.py [--check|--sync] [--quiet] [--root=<repo>] [--map=<arquivo>]",
            file=sys.stderr,
        )
        return 2
    if opts["mode"] == "help":
        print("uso: python scripts/check_module_map.py [--check|--sync] [--quiet] [--root=<repo>] [--map=<arquivo>]")
        return 0

    if opts["mode"] == "sync":
        res = sync_code_map(root=opts["root"], map_name=opts["map_name"])
    else:
        res = check_code_map(root=opts["root"], map_name=opts["map_name"])

    if not res["ok"]:
        if opts["quiet"]:
            print(f"FAIL: check_module_map ({len(res['errors'])} problema(s): {res['errors'][0]})", file=sys.stderr)
        else:
            print(f"FAIL: check_module_map ({len(res['errors'])} problema(s)):\n- " + "\n- ".join(res["errors"]), file=sys.stderr)
        return 1

    scope = (
        f"mapa {res['map_name']}, {res['routes']} rotas, "
        f"bloco de {res['block_chars']} chars"
    )
    if opts["mode"] == "sync":
        msg = "espelhado em AGENTS.md" if res["written"] else "ja espelhado (nada reescrito)"
        print(f"PASS: check_module_map sync — {scope} ({msg}).")
    else:
        print(
            f"PASS: check_module_map — {res['scope_files']} fontes cobertas por {res['cited']} entradas, "
            f"{scope}, espelho em AGENTS.md em dia."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
