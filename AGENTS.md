# AGENTS.md — PDF-agent (CompressPDF)

Notas operacionais permanentes para agentes de código em `D:\Projetos\PDF-agent`.

## Mapa do código

<!-- code-map:begin -->
Rotas por tarefa: [Rotas por tarefa](MODULE-MAP.md#rotas-por-tarefa).
1. Leia só o começo do mapa (primeiras 30 a 45 linhas): ali está a tabela de rotas.
2. Localize o `id` da rota e abra só o primeiro arquivo indicado, por faixa curta (o trecho com o símbolo).
3. Confirme o símbolo no código e a prova/teste citada na mesma linha.
4. Sem rota: busque o termo no mapa com `grep -n` (saída delimitada) e leia só a seção da área; nunca leia `compress.py` ou o mapa inteiro nem varra o repo.
5. Estrutura mudou (arquivo, comando, módulo, script ou doc)? Atualize `MODULE-MAP.md`, rode `python scripts/check_module_map.py --sync` e depois `python scripts/check_module_map.py`.
<!-- code-map:end -->

- O mapa completo (áreas, faixas internas de `compress.py`, divergências e manutenção) está em `MODULE-MAP.md`.
- Contratos específicos por tema: [METODO.md](docs/METODO.md) (parâmetros do motor), [COMANDOS.md](docs/COMANDOS.md) (novos subcomandos, shims e variáveis de ambiente) e [UPDATE.md](UPDATE.md) (runbook completo de release — obrigatório ler antes de qualquer entrega).

## Invariantes obrigatórios

- **Versão sincronizada em dois lugares:** `compress.py` (`VERSAO`) e `instalador/PDFagent.iss` (`#define Versao`). Nunca alterar apenas um.
- **Zero segredos no Git:** credenciais do R2 e chave privada vivem somente em `release/r2_config.json` e `release/update_private_key.pem` (gitignored). Nunca embutir chaves reais em código, testes ou artefatos.
- **Onedir vs Onefile:** o instalador e o updater por diff distribuem `dist/PDFagent/` (`onedir`); `dist/PDFagent.exe` (`onefile`) é portátil e fica fora de `ProcessPoolExecutor` e do updater por diff.
- **Build PyInstaller:** nunca usar `--collect-all pymupdf`; preservar `--hidden-import app`, `--hidden-import progresso` e `--collect-submodules commands` (`scripts/build_exe.py`).
- **Release e instalação local:** nunca gerar release sem pedido explícito do usuário, nunca commitar `dist/`/`build/`/`*.spec`, e nunca sobrescrever a instalação local de `C:\Program Files\PDFagent` durante testes de release (ver `UPDATE.md` §0.2.9).

## Comandos & gates

- **Git neste host Windows:** prefixe comandos git com `$env:GIT_CONFIG_COUNT='0'` (PowerShell) ou `GIT_CONFIG_COUNT=0` quando necessário.
- **Mapa e orçamento de contexto:** `python scripts/check_module_map.py` (verifica inventário 1:1, rotas, espelho e `.ignore`) e `python scripts/check_module_map.py --sync` (reespelha somente o bloco curado acima).
- **Pre-commit hook:** `python scripts/install_hooks.py` configura `core.hooksPath = .githooks`, bloqueando commits com `MODULE-MAP.md` fora de sincronia. Nunca usar `--no-verify` ou `--force`.
- **Gate completo:** `python scripts/verificar.py` antes de entregas/releases (ou testes focados em `tests/test_*.py` durante desenvolvimento).
