# MODULE-MAP — PDF-agent (CompressPDF)

> Mapa operacional do projeto: **rotas por tarefa no topo** (§ Rotas) e inventário arquivo→função 1:1 por área.
> Fontes da verdade complementares: `AGENTS.md` (invariantes permanentes), `docs/METODO.md` (parâmetros e engenharia reversa do motor), `docs/COMANDOS.md` (contrato de subcomandos/shims/env vars) e `UPDATE.md` (runbook de release).
> Manutenção: `python scripts/check_module_map.py` verifica inventário, rotas, espelho e orçamento de contexto. Para sincronizar apenas o bloco curado do `AGENTS.md`, use `python scripts/check_module_map.py --sync`.

## Rotas por tarefa

| id | Pedido / sinônimos | Primeiro arquivo | Prova / guia |
|---|---|---|---|
| compressao-niveis | comprimir, perfis, Extreme, Recommended, Low, LEVELS, VERSAO, --in-place | [compress.py](compress.py) | [test_levels.py](tests/test_levels.py) e [METODO.md](docs/METODO.md) |
| pipeline-imagens | reamostragem, JPEG, Flate, Group4, G4, JBIG2, SMask, pool de imagens | [compress.py](compress.py) | [test_pipeline_imagens.py](tests/test_pipeline_imagens.py) e [test_g4_strip.py](tests/test_g4_strip.py) |
| fontes-subset-merge | fontes, subset, merge de fontes, TrueType, cmap, ToUnicode, consolidação | [compress.py](compress.py) | [test_coleta_fontes.py](tests/test_coleta_fontes.py), [test_consolidacao.py](tests/test_consolidacao.py) e [test_cmap_truetype.py](tests/test_cmap_truetype.py) |
| clip-dpi-conteudo | clip de imagem, DPI efetivo, content stream, normalização, casas decimais | [compress.py](compress.py) | [test_dpi_pacotes.py](tests/test_dpi_pacotes.py) e [test_paridade.py](tests/test_paridade.py) |
| cli-subcomandos | CLI, subcomando novo, COMMANDS, retrocompatibilidade, shim no PATH | [cli.py](cli.py) | [COMANDOS.md](docs/COMANDOS.md) e [gerar_shims.py](scripts/gerar_shims.py) |
| gui-principal | interface gráfica, Tkinter, janela principal, botão de atualização, App | [app.py](app.py) | [test_app_update.py](tests/test_app_update.py) e [test_updater_ui.py](tests/test_updater_ui.py) |
| menu-contexto | botão direito, Explorer, tela única, Comprimir ou Dividir, migração de registro | [commands/menu.py](commands/menu.py) | [test_menu_contexto.py](tests/test_menu_contexto.py) e [test_menu_migracao.py](tests/test_menu_migracao.py) |
| dividir-pdf | split, dividir por limite em MB, páginas inteiras, pdfsplit, PDFAGENT_LIMITE | [commands/split.py](commands/split.py) | [test_split.py](tests/test_split.py) |
| progresso-janela | --avisar, janela de progresso, barra, cronômetro, console oculta, conhost | [progresso.py](progresso.py) | [test_progresso.py](tests/test_progresso.py) |
| updater-protocolo | manifesto, schema 2, assinatura RSA-4096, SHA-256, classificação diff, semver | [updater/protocol.py](updater/protocol.py) | [test_updater_protocol.py](tests/test_updater_protocol.py) |
| updater-motor-gui | PDFagentUpdater, transação, staging, rollback, lock, GUI standalone do updater | [updater/apply.py](updater/apply.py) | [test_updater_apply.py](tests/test_updater_apply.py) e [harness_updater.py](tools/harness_updater.py) |
| build-executavel | PyInstaller, onedir, onefile, PDFagent.exe, build-info.json, freeze_support | [scripts/build_exe.py](scripts/build_exe.py) | [test_executavel.py](tests/test_executavel.py) e [UPDATE.md](UPDATE.md) |
| instalador-windows | Inno Setup, PDFagent.iss, Setup, registro HKCU, menu de contexto, PATH | [instalador/PDFagent.iss](instalador/PDFagent.iss) | [test_menu_migracao.py](tests/test_menu_migracao.py) e [UPDATE.md](UPDATE.md) |
| release-r2 | publicar no R2, sync_manifest.json, pacote full ZIP, chave RSA, GitHub release | [scripts/sync_r2.py](scripts/sync_r2.py) | [UPDATE.md](UPDATE.md) e [bancada_update.py](tools/bancada_update.py) |
| gate-verificacao | gate, verificar.py, paridade estrutural, documento de estresse, regressões | [scripts/verificar.py](scripts/verificar.py) | [test_paridade.py](tests/test_paridade.py) e [test_paridade_lab.py](tests/test_paridade_lab.py) |
| mapa-ferramenta | mapa, rotas, cobertura, drift, code-map, bloco curado, pre-commit, .ignore | [scripts/check_module_map.py](scripts/check_module_map.py) | [test_module_map.py](tests/test_module_map.py) |

<!-- code-map:begin -->
Rotas por tarefa: [Rotas por tarefa](MODULE-MAP.md#rotas-por-tarefa).
1. Leia só o começo do mapa (primeiras 30 a 45 linhas): ali está a tabela de rotas.
2. Localize o `id` da rota e abra só o primeiro arquivo indicado, por faixa curta (o trecho com o símbolo).
3. Confirme o símbolo no código e a prova/teste citada na mesma linha.
4. Sem rota: busque o termo no mapa com `grep -n` (saída delimitada) e leia só a seção da área; nunca leia `compress.py` ou o mapa inteiro nem varra o repo.
5. Estrutura mudou (arquivo, comando, módulo, script ou doc)? Atualize `MODULE-MAP.md`, rode `python scripts/check_module_map.py --sync` e depois `python scripts/check_module_map.py`.
<!-- code-map:end -->

## Panorama — escala, camadas e divergências

- **Hotspots** (risco concentrado): `compress.py` (5.899 linhas, ~221 KB — motor completo de compressão, imagens, fontes, clip, DPI e normalização) e `updater/apply.py` (1.949 linhas, ~82 KB — motor transacional + `StandaloneUpdaterUI`). Todo o resto tem < 510 linhas.
- **Escopo do inventário 1:1:** todos os `.py` da raiz + `commands/` + `updater/` + `scripts/` + `tools/` + `instalador/` + `release/` + `.githooks/` + `docs/*.md` canônicos + manifests/launchers raiz (`CompressPDF.bat`, `README.md`, `UPDATE.md`, `requirements*.txt`, `.ignore`). Exceções documentadas fora do 1:1: `docs/RELEASE-[0-9]*.md` (notas históricas imutáveis por versão), `docs/img/**` e `assets/**` (binários visuais), `tests/**` (provas das rotas e seção informativa §8).
- **Camadas:**
  - Entrada & UI: `app.py` (entrypoint do `.exe` + GUI Tkinter + boot check do updater + migração do menu) · `cli.py` (despachante `COMMANDS`) · `progresso.py` (janela única `--avisar`) · `commands/menu.py` (tela única do botão direito).
  - Motores de PDF: `compress.py` (núcleo 3 níveis + pools de processo) · `commands/split.py` (divisão por páginas inteiras via busca exponencial/binária em RAM).
  - Atualização: `updater/protocol.py` (manifesto schema 2 assinado com RSA-4096 em stdlib pura) · `updater/apply.py` (lock, journal, staging, swap atômico, rollback e GUI standalone).
  - Build, release e validação: `scripts/build_exe.py`, `scripts/build_updater.py`, `scripts/empacota_full.py`, `scripts/gerar_shims.py`, `scripts/sync_r2.py`, `instalador/PDFagent.iss`, `scripts/verificar.py`, `scripts/check_module_map.py`, `.githooks/pre-commit`.
- **Rotas críticas:** compressão (`cli.py` → `compress.main` → `compress.comprimir` → coleta fontes → consolidação/merge/subset → clip+DPI → pool imagens → normalização conteúdo → save); menu do Explorer (`PDFagent.exe menu "%1"` → `cli.py` → `commands/menu.py` → `compress._in_place` ou `commands.split.dividir`); atualização (`app.py` → `updater/protocol.py` → staging em `%TEMP%` → `PDFagentUpdater.exe` / `updater/apply.py` → swap + verificação de start + rollback).
- **Divergências conhecidas (não assumir pelo comentário do topo):**
  - `updater/apply.py` diz no docstring da linha 9 “sem a GUI standalone”, mas contém `StandaloneUpdaterUI` desde a v1.3.0 (sem argumentos o exe abre a GUI).
  - `instalador/PDFagent.iss` diz na linha 1 “per-usuário (não pede admin)”, mas usa `PrivilegesRequired=admin`, `{autopf}\\PDFagent` e `[Dirs] Permissions: users-modify` para que o updater rode sem UAC.
  - `VERSAO` está duplicada em `compress.py` e `#define Versao` em `instalador/PDFagent.iss` (dívida documentada em `UPDATE.md` §2).
  - `cli.py` linha 4 cita `comandos/<nome>.py` no docstring, mas o pacote real é `commands/`.

## Regras transversais

1. **Versão sincronizada em dois lugares:** `compress.py` (`VERSAO`) e `instalador/PDFagent.iss` (`#define Versao`).
2. **Zero segredos no Git:** `release/r2_config.json` e `release/update_private_key.pem` ficam fora do repo (`.gitignore`); apenas `release/r2_config.example.json` é versionado.
3. **Onedir vs Onefile:** o instalador e o updater por diff usam `dist/PDFagent/` (`onedir`); `dist/PDFagent.exe` (`onefile`) é portátil e não usa pool de processos nem diff update.
4. **Nunca gerar release sem pedido explícito** e **nunca atualizar a instalação local do PC ao gerar release** (ver `UPDATE.md` §0.2.9).
5. **Nunca commitar artefatos gerados** (`dist/`, `build/`, `*.spec`, `*.log`).
6. **Orçamento de PyInstaller:** nunca `--collect-all pymupdf`; preservar `--hidden-import app`, `--hidden-import progresso` e `--collect-submodules commands` (`scripts/build_exe.py`).

## 1. Entrypoints, GUI e manifesto

| Arquivo | Símbolos principais | Função |
|---|---|---|
| `app.py` | `App`, `run_gui`, `formato_comando_menu`, `migra_menu_contexto`, `_precisa_atualizar`, `_icone`, `_anexa_console` | Entrypoint do `.exe` (chama `freeze_support()` e delega argumentos ao `cli.main`), GUI Tkinter principal (lote + níveis), check de atualização no boot/botão verde e migração do menu de contexto no HKCU. |
| `cli.py` | `COMMANDS`, `SINONIMOS`, `main`, `_executa`, `_parece_entrada`, `_ajuda` | Despachante de subcomandos (`compress`, `split`, `menu`, `gui`), `--version`, `--help` e retrocompatibilidade para `PDFagent arquivo.pdf` / `--in-place`. |
| `progresso.py` | `Janela`, `executar`, `LIMITE_PADRAO_MB`, `LIMITE_MINIMO_MB`, `LIMITE_MAXIMO_MB`, `NIVEIS` | Janela única Tkinter do modo `--avisar`: mostra fase `[1]..[6]`, barra, cronômetro congelado no fim e pergunta interativa de limite/compressão no split via CLI. |
| `CompressPDF.bat` | launcher Windows | Lança `dist\\PDFagent.exe` se existir; caso contrário cai para `python app.py` (instala dependências se necessário). |
| `README.md` | visão geral e uso | Porta de entrada do repositório: métricas medidas vs iLovePDF, comandos, instalador, updater e níveis. |
| `UPDATE.md` | runbook de release | Fonte da verdade passo a passo para bump, gate, build do updater/exe/instalador, sync R2, SHA-256 e GitHub Release. |
| `requirements.txt` | dependências runtime | Bibliotecas do app (`pikepdf`, `Pillow`, `fontTools`, `pymupdf`). |
| `requirements-release.txt` | dependências release | Bibliotecas usadas só no publish (`boto3`, `cryptography`). |
| `.ignore` | filtro ripgrep | Oculta ativos binários versionados (`*.png`, `*.ico`) e mantém allowlist explícita `!compress.py` (>200 KB editado à mão). |

## 2. Motor de compressão

| Arquivo | Símbolos principais | Função |
|---|---|---|
| `compress.py` | `VERSAO`, `LEVELS`, `NIVEIS_VALIDOS`, `comprimir`, `_in_place`, `_console_oculta`, `main` | Núcleo completo de compressão (réplica 3-Heights / iLovePDF nos 3 níveis): coleta/consolidação/merge/subset de fontes, clip e DPI efetivo, reamostragem/recompressão paralela de imagens (JPEG/Flate/G4/JBIG2 + SMask), strip/XMP e normalização de content streams. |

### 2.1 Faixas internas de `compress.py` (leitura por fatia — nunca ler o arquivo inteiro)

| Faixa | Área | Símbolos de entrada |
|---|---|---|
| L39–180 | Constantes, `VERSAO` e perfis `LEVELS` | `NIVEIS_VALIDOS`, `VERSAO`, `LEVELS` |
| L183–588 | Recursos vivos, controle de processos e coleta de fontes (serial + pool + cache) | `_pode_processo`, `_pacotes_recursos`, `_walk_fontes_pacote`, `_usos_e_codigos` |
| L590–1053 | Política de subset, CFF/CID e substituição das 14 fontes padrão | `_politica_subset`, `_subset_fontes_cff`, `_subset_fontes_cid`, `_substitui_fontes_padrao` |
| L1056–1296 | Cálculo de DPI efetivo (pacotes picklable + caminhamento + página) | `_pacotes_dpi`, `_caminha_dpi`, `_tamanhos_na_pagina`, `_dpi_efetivo` |
| L1298–2134 | Pipeline de imagens e máscaras (`prepare` → worker → `apply`: JPEG/Flate/G4/JBIG2) | `_g4_bytes`, `_jbig2_bytes`, `_prepara_job`, `_processa_job`, `_aplica_job`, `_recomprime_mascaras` |
| L2136–2384 | Strip de metadados/assinaturas e carimbo XMP/DocInfo | `_remove_assinaturas`, `_aplica_strip`, `_carimba` |
| L2386–3444 | ToUnicode, cmaps, assinaturas e consolidação de imagens/charprocs/fontes | `_parse_tounicode`, `_assinatura_fonte`, `_consolida_imagens`, `_consolida_fontes` |
| L3446–4315 | TrueType cmap (ISO 32000-1), merge de fontes e subset em lote | `_garante_cmap`, `_abre_tt`, `_merge_subset_fontes`, `_subset_fontes`, `_remove_fontes_padrao` |
| L4317–4729 | Rastreio de draws/paths e recorte de imagens (`ClipImages`) | `_rastreia_draws`, `_coleta_draws`, `_aplica_clip_imagens` |
| L4731–5245 | Normalização de content streams, remoção de MC e verificação de render | `_normaliza_instrucoes`, `_normaliza_conteudo`, `_unifica_conteudo`, `_pior_diferenca_render` |
| L5258–5899 | Pools de thread/processo, orquestrador `comprimir()`, `_console_oculta`, `_in_place` e CLI `main()` | `_workers_processo`, `comprimir`, `_console_oculta`, `_in_place`, `main` |

## 3. Subcomandos (`commands/`)

| Arquivo | Símbolos principais | Função |
|---|---|---|
| `commands/__init__.py` | pacote | Marca o pacote de subcomandos despachados por `cli.py`. |
| `commands/menu.py` | `valida_limite_mb`, `executar_compressao`, `executar_divisao`, `Janela`, `main` | Tela única compacta em seções do menu de contexto (`PDFagent.exe menu "%1"`): seções Comprimir e Dividir com opções inline (Baixo/Médio/Alto) e progresso direto. |
| `commands/split.py` | `LIMITE_PADRAO_MB`, `_como_bytes`, `_partes`, `dividir`, `main` | Divide PDF em partes por páginas inteiras respeitando limite em bytes (comprime antes por padrão; busca exponencial + binária em RAM). |

## 4. Updater transacional (`updater/`)

| Arquivo | Símbolos principais | Função |
|---|---|---|
| `updater/__init__.py` | pacote | Marca o pacote do updater do PDFagent. |
| `updater/__main__.py` | entrypoint | Ponto de entrada do `PDFagentUpdater.exe` (PyInstaller) chamando `updater.apply.main`. |
| `updater/protocol.py` | `SyncError`, `MANIFEST_URL`, `UPDATE_PUBLIC_KEY_N`, `version_key`, `canonical_manifest`, `verify_signature`, `validate_manifest`, `fetch_manifest`, `classify_files` | Protocolo do manifesto schema 2 em stdlib pura: verificação RSA-4096 (`pow(sig, e, n)`), validação de paths/tamanhos, semver e diff local×remoto. |
| `updater/apply.py` | `UpdateError`, `validate_zip`, `validate_install_tree`, `apply_sync_transaction`, `execute`, `fetch_full_releases`, `StandaloneUpdaterUI`, `run_standalone`, `main` | Motor transacional (lock, journal, staging no mesmo volume, swap atômico, verificação de start, rollback e recuperação de transação interrompida) + GUI standalone de reparo/update. |

## 5. Build, instalador e release (`scripts/`, `instalador/`, `release/`)

| Arquivo | Símbolos principais | Função |
|---|---|---|
| `scripts/build_exe.py` | `_build`, `_copia_updater`, `main` | Empacota `dist/PDFagent/` (`onedir`) e `dist/PDFagent.exe` (`onefile`) com exclusões de tamanho, copia `PDFagentUpdater.exe`, grava `build-info.json` e dispara `gerar_shims.py`. |
| `scripts/build_updater.py` | `main` | Empacota `dist/PDFagentUpdater.exe` (`onefile`, `--windowed`, com `assets/pdfagent-updater.ico`). |
| `scripts/empacota_full.py` | `main` | Gera `dist/PDFagent-onedir-<versao>.zip` (pacote completo para instalação/reparo via updater). |
| `scripts/gerar_shims.py` | `main` | Lê `cli.COMMANDS` e gera os shims `.cmd` (`pdfcompress.cmd`, `pdfsplit.cmd`) dentro de `dist/PDFagent/`. |
| `scripts/gerar_chave_updater.py` | `main` | Gera uma única vez o par RSA-4096 (`release/update_private_key.pem`) e imprime o módulo público para `updater/protocol.py`. |
| `scripts/sync_r2.py` | `snapshot`, `sign_manifest`, `main` | Faz snapshot SHA-256 de `dist/PDFagent`, envia só o diff ao Cloudflare R2 (`--dry-run`/`--prune`) e assina/publica `sync_manifest.json`. |
| `scripts/make_icon.py` | `lerp`, `gradiente`, `main` | Gera `assets/pdfagent-master.png`, `assets/pdfagent-preview.png` e `assets/pdfagent.ico` multi-tamanho. |
| `scripts/make_menu_icons.py` | `_squircle`, `comprimir`, `dividir`, `main` | Gera `assets/btn_comprimir.png` e `assets/btn_dividir.png` (60×60px modernos) usados pelas seções de `commands/menu.py`. |
| `scripts/make_updater_icon.py` | `lerp`, `base_gradiente`, `anel`, `main` | Gera `assets/pdfagent-updater-master.png`, `assets/pdfagent-updater-preview.png` e `assets/pdfagent-updater.ico`. |
| `instalador/PDFagent.iss` | `#define Versao`, `[Setup]`, `[Dirs]`, `[Registry]`, `[Code]` | Script Inno Setup 6: instala `dist/PDFagent/*` em `{autopf}\\PDFagent` com permissão `users-modify`, PATH, menu de contexto único e limpeza do submenu legado. |
| `release/r2_config.example.json` | template JSON | Exemplo versionado das chaves/bucket esperadas em `release/r2_config.json` (real fica gitignored). |

## 6. Verificação, diagnóstico, hooks e ferramentas (`scripts/`, `tools/`, `.githooks/`)

| Arquivo | Símbolos principais | Função |
|---|---|---|
| `scripts/verificar.py` | `teste_mapa`, `teste_niveis`, `teste_paridade`, `teste_paridade_lab`, `main` | Gate único do projeto: mapa de módulos, níveis, CLI, launcher, regressões de fontes/DPI/progresso/menu/updater e paridade estrutural + documento de estresse. |
| `scripts/check_module_map.py` | `check_map_coverage`, `check_code_map`, `sync_code_map`, `in_scope`, `main` | Gate do `MODULE-MAP.md` + `AGENTS.md` + `.ignore`: valida inventário 1:1, rotas, bloco curado, espelho (`--sync`) e orçamento de contexto (R1–R4). |
| `scripts/install_hooks.py` | `main` | Configura `git config core.hooksPath .githooks` de forma segura no Windows (`GIT_CONFIG_COUNT=0`). |
| `.githooks/pre-commit` | hook Git | Roda `scripts/check_module_map.py` e `tests/test_module_map.py` a cada commit para impedir drift do mapa após edições no código. |
| `scripts/compara_saidas.py` | `censo`, `main` | Compara dois PDFs objeto a objeto (streams e dicionários) para diagnóstico de paridade. |
| `scripts/diag_conteudo.py` | `conta`, `main` | Compara operadores de content stream entre dois PDFs de mesmo layout. |
| `scripts/diag_fontes.py` | `tn`, `base`, `coleta`, `relatorio` | Compara programas de fonte por tipo de letra entre dois PDFs. |
| `scripts/mede_tempo.py` | `roda`, `main` | Executa N rodadas cronometradas de compressão (com `--fases`) para benchmark A/B. |
| `tools/bancada_update.py` | `main` | Testa o caminho real do app contra o manifesto publicado (manifesto → diff → updater real). |
| `tools/harness_updater.py` | `main` | Teste E2E offline do updater (sem R2): aplica diff real, remove órfão, valida start e exercita rollback. |
| `tools/verifica_updater.py` | `checa_botao_verde`, `checa_full` | Valida o fluxo do botão verde e o reparo completo (`--full`) do updater. |

## 7. Documentação canônica (`docs/`)

| Arquivo | Tema | Função |
|---|---|---|
| `docs/COMANDOS.md` | subcomandos e env vars | Contrato para novos subcomandos, shims `.cmd`, variáveis `PDFAGENT_*`/`COMPRESSPDF_*` e orçamento de tamanho do `.exe`. |
| `docs/HANDOFF.md` | continuidade técnica | Registro de rodadas, tempos por fase, lições aprendidas de paralelismo/paridade e diagnóstico rápido. |
| `docs/METODO.md` | engenharia reversa | Tabela exata dos parâmetros do iLovePDF / 3-Heights, evidências binárias e limitações conhecidas. |
| `docs/RELATORIO.md` | benchmarks consolidados | Relatório comparativo consolidado de tamanho, PSNR, render e extração de texto vs iLovePDF. |
| `docs/RELEASE-TEMPLATE.md` | template de release | Molde preenchido em `docs/RELEASE-<versao>.md` a cada release publicada no GitHub. |

Exceções documentadas fora do inventário 1:1 (mantidas sem exigir linha a cada ativo/release):
- `docs/RELEASE-[0-9]*.md`: notas históricas imutáveis de releases publicadas (`1.0.0` até a última).
- `docs/img/**` e `assets/**`: imagens e ícones binários (excluídos da busca textual por `.ignore`).
- `tests/**`: provas citadas em `## Rotas por tarefa` e resumidas em §8 abaixo.

## 8. Suíte de testes (informativa)

| Grupo | Arquivos em `tests/` |
|---|---|
| Níveis e paridade | `test_levels.py`, `test_paridade.py`, `test_paridade_lab.py` |
| Imagens e bitonal | `test_pipeline_imagens.py`, `test_g4_strip.py`, `test_dpi_pacotes.py` |
| Fontes e consolidação | `test_coleta_fontes.py`, `test_consolidacao.py`, `test_cmap_truetype.py` |
| CLI, split, menu e progresso | `test_split.py`, `test_menu_contexto.py`, `test_menu_migracao.py`, `test_progresso.py`, `test_executavel.py` |
| Updater e UI | `test_updater_protocol.py`, `test_updater_apply.py`, `test_app_update.py`, `test_updater_ui.py` |
| Contrato do mapa e contexto | `test_module_map.py` |

## 9. Manutenção do mapa e orçamento de contexto

- **Quando editar código:** adicionou, removeu ou renomeou arquivo em escopo, mudou responsabilidade principal ou rota? Atualize a linha correspondente neste arquivo e rode:
  - `python scripts/check_module_map.py --sync` (se o bloco curado mudou — nunca edite os dois lados à mão);
  - `python scripts/check_module_map.py` (valida inventário 1:1, rotas, espelho e orçamento de contexto);
  - `python tests/test_module_map.py` (valida as guardas do próprio gate).
- **Proteção automática no commit:** `python scripts/install_hooks.py` aponta `core.hooksPath` para `.githooks`, cujo `pre-commit` roda `check_module_map.py` e `tests/test_module_map.py` antes de aceitar qualquer commit. `scripts/verificar.py` também executa o gate de mapa.
- **Orçamento de contexto (R1–R4, fail-closed):**
  - **R1:** `AGENTS.md` da raiz ≤ 5.000 bytes UTF-8.
  - **R2:** `.ignore` obrigatório na raiz e versionado.
  - **R3:** todo arquivo de texto ≥ 200 KB precisa estar coberto no `.ignore` (ignorado ou allowlist explícita `!caminho`, como `!compress.py`), e nenhum `AGENTS.md`/`CLAUDE.md` aninhado pode ficar visível na busca efetiva (`rg --files`).
  - **R4:** padrão obsoleto no `.ignore` que não casa com nenhum arquivo existente no repo reprova.
