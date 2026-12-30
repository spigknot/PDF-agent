# PDFagent 1.3.8

Menu de contexto redesenhado em tela única enxuta por seções, rótulos de
compressão em português (**Baixo / Médio / Alto**) e fim definitivo das telas
de terminal piscando durante a compressão de imagens bitonais.

## O que mudou

- **Fim das telas de terminal durante a compressão de imagens (`jbig2.exe`).**
  `_jbig2_bytes()` agora passa `CREATE_NO_WINDOW`, `STARTUPINFO(SW_HIDE)` e
  `stdin=DEVNULL` em todas as chamadas ao `jbig2.exe` (modos genérico e
  simbólico). Em documentos extensos com dezenas ou centenas de imagens 1-bit,
  os workers de processo não abrem mais janelas de terminal em cascata.
- **Rótulos em português em toda a interface**: `Low / Recommended / Extreme`
  agora aparecem como **Baixo**, **Médio** (padrão) e **Alto** no menu de
  contexto, na janela principal (`app.py`) e no diálogo `--avisar`
  (`progresso.py`), mantendo os valores internos (`low / recommended / extreme`)
  na CLI e nos motores.
- **Menu de contexto em tela única por seções (sem telas intermediárias).**
  As telas secundárias de Comprimir e Dividir foram eliminadas; clicar no botão
  de qualquer seção inicia a operação direto na tela de progresso:
  - **Seção Comprimir**: botão-ícone + dropdown de nível (`Baixo` / `Médio` /
    `Alto`, padrão `Médio`) logo abaixo;
  - **Seção Dividir**: botão-ícone + limite máximo em MB (`1,6`) + checkbox
    **Comprimir** com dropdown de nível logo ao lado.
- **Estética moderna e compacta**: janela auto-dimensionada (~338×223 px) em
  cartões extensíveis para futuras seções, ícones 60×60 px redesenhados em
  supersampling 4× (índigo para Comprimir, teal para Dividir) e botões justos
  ao ícone (60×60 px, sem espaço vazio interno). Os PNGs agora também entram no
  build PyInstaller (`--add-data`).
- **Governança de código**: adicionados `MODULE-MAP.md`, `AGENTS.md`, `.ignore`,
  `scripts/check_module_map.py` e hook `.githooks/pre-commit` integrados ao gate.

## Gate (`scripts/verificar.py`)

```
[OK] mapa de módulos (MODULE-MAP + AGENTS)
[OK] testes de nivel (3 niveis)
[OK] CLI falha com exit code != 0               rc=1
[OK] CLI: subcomandos + retrocompatibilidade
[OK] launcher .bat (sintaxe e caminho)
[OK] consolidacao de objetos (ToUnicode)
[OK] cmap TrueType simples (ISO 32000-1)
[OK] coleta de fontes (pool x serial)
[OK] DPI efetivo (pacote x serial)
[OK] executavel (freeze_support / onefile)
[OK] progresso (janela única / console oculta)
[OK] menu de contexto (atalho -> motor split)
[OK] menu (migração x instalador / PATH)
[OK] updater (rótulo do check)
[OK] paridade no documento de estresse          0/3 combinacoes do documento de estresse com problema
[OK] paridade estrutural vs iLovePDF            0/21 com diferenca
PASS — tudo dentro do esperado
```

## Instalação

1. `PDFagent-Setup-1.3.8.exe` — instala em `C:\Program Files\PDFagent` (UAC uma
   vez; a pasta fica gravável para o atualizador aplicar diffs sem novo UAC).
2. Portátil: `PDFagent.exe` (GUI sem argumentos, CLI com argumentos).
3. Quem já tem instalado: o botão verde baixa só o diff (6 arquivos nesta versão).

## SHA-256

```
99b6c1cca2c3dd67a5aaf3320bb59e9440b9adf5335fe362314660b7e56582c3  PDFagent.exe
82f55eb1b0ed8e20034e8497ebd06d083b4192ba6e2d64c8572fdaecbda09e69  PDFagent-Setup-1.3.8.exe
926a5e612a355d63628cb671ab2bfb58c9e238d94039ca324c8053271b185ffe  PDFagent-onedir-1.3.8.zip
8190b57ad607b614886f8186f8832096113eda16c68a34b43ff6f999e0c2f72b  PDFagentUpdater.exe
```

## Limitações conhecidas

Ver `docs/METODO.md` §4b. Resumo: JBIG2 (sem codificador open-source no
projeto), subsetter CFF próprio e `ClipImages` de paths curvos.
