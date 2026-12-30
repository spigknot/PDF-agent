"""Gate unico de verificacao do CompressPDF/PDF-agent.

Roda, em sequencia:
  1. testes unitarios de nivel           (tests/test_levels.py)
  2. paridade estrutural vs iLovePDF      (tests/test_paridade.py)  [se REA-lab existir]
  3. launcher .bat (sintaxe + caminho)    (simula sem abrir a GUI)
  4. exit code do CLI em falha            (precisa ser != 0)

Uso:  python scripts/verificar.py [--lab CAMINHO] [--max-difs N]
Saida: resumo PASS/FAIL; exit 1 se algum item falhar.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
LAB_PADRAO = r"C:\Users\Gustavo\Desktop\REA-lab"
BAT = os.path.join(RAIZ, "CompressPDF.bat")


def roda(comando, cwd=None, timeout=1800):
    p = subprocess.run(comando, cwd=cwd or RAIZ, capture_output=True,
                       text=True, errors="replace", timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def item(nome, ok, detalhe=""):
    print("  [%s] %-42s %s" % ("OK" if ok else "FALHA", nome, detalhe))
    return ok


def teste_niveis():
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_levels.py")])
    ok = rc == 0 and "TUDO OK" in saida
    return item("testes de nivel (3 niveis)", ok,
                "" if ok else saida.strip().splitlines()[-1][:120])


def teste_paridade(lab, max_difs):
    if not os.path.isdir(os.path.join(lab, "originais")):
        print("  [pulado] paridade estrutural: corpus ausente em %s" % lab)
        return True, None
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_paridade.py"),
                      "--lab", lab])
    m = re.search(r"(\d+)/(\d+) combinacoes com diferenca estrutural", saida)
    n_difs = int(m.group(1)) if m else -1
    total = int(m.group(2)) if m else 0
    maior = "MAIOR" in saida
    ok = (rc in (0, 1)) and not maior and 0 <= n_difs <= max_difs
    det = "%d/%d com diferenca" % (n_difs, total) if n_difs >= 0 else "nao parseou"
    if maior:
        det += " | ARQUIVO MAIOR QUE O ILOVEPDF"
    return item("paridade estrutural vs iLovePDF", ok, det), n_difs


def teste_launcher():
    if not os.path.exists(BAT):
        return item("launcher .bat", False, "CompressPDF.bat ausente")
    with open(BAT, encoding="utf-8", errors="replace") as f:
        conteudo = f.read()
    if "cd /d \"%~dp0\"" not in conteudo:
        return item("launcher .bat", False, "sem cd /d \"%~dp0\"")
    # roda uma copia que nao abre a GUI: neutraliza os DOIS launches (o do
    # dist\PDFagent.exe e o do pythonw). Lancar a GUI aqui trava o subprocess:
    # o processo grafico herda os pipes e o communicate() espera o EOF.
    neutro = "echo LAUNCH_OK cd=%~dp0"
    testavel = (conteudo
                .replace('start "" "%~dp0dist\\PDFagent.exe"', neutro)
                .replace('start "" "%PYW%" app.py', neutro))
    tmp = os.path.join(RAIZ, "_verifica_launcher.bat")
    try:
        with open(tmp, "w", encoding="ascii", errors="replace", newline="\r\n") as f:
            f.write(testavel)
        rc, saida = roda(["cmd", "/c", "_verifica_launcher.bat"], timeout=60)
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass
    ok = rc == 0 and "LAUNCH_OK cd=%s" % RAIZ in saida
    return item("launcher .bat (sintaxe e caminho)", ok,
                "" if ok else saida.strip()[:120])


def teste_exit_code():
    rc, saida = roda([PY, os.path.join(RAIZ, "compress.py"),
                      "arquivo_que_nao_existe.pdf"], timeout=180)
    ok = rc != 0
    return item("CLI falha com exit code != 0", ok, "rc=%d" % rc)


def teste_cli():
    """Contrato do cli.py: subcomando, retrocompatibilidade e rc de uso."""
    app = os.path.join(RAIZ, "app.py")
    rc1, s1 = roda([PY, app, "--version"])
    rc2, s2 = roda([PY, app, "--help"])
    rc3, _ = roda([PY, app, "comando_que_nao_existe"])
    problemas = []
    if not (rc1 == 0 and "PDFagent" in s1):
        problemas.append("--version")
    if not (rc2 == 0 and "compress" in s2 and "gui" in s2):
        problemas.append("--help sem comandos")
    if rc3 != 2:
        problemas.append("comando invalido rc=%d (esperado 2)" % rc3)
    return item("CLI: subcomandos + retrocompatibilidade", not problemas,
                ", ".join(problemas))


def teste_consolidacao():
    """Regressao de consolidacao: fontes com /ToUnicode diferente nao fundem."""
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_consolidacao.py")])
    ok = rc == 0 and "TUDO OK" in saida
    return item("consolidacao de objetos (ToUnicode)", ok,
                "" if ok else saida.strip().splitlines()[-1][:120])


def teste_cmap_truetype():
    """cmap de TrueType simples: /WinAnsiEncoding -> (3,1), sem /Encoding -> (3,0)."""
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_cmap_truetype.py")])
    ok = rc == 0 and "TUDO OK" in saida
    return item("cmap TrueType simples (ISO 32000-1)", ok,
                "" if ok else saida.strip().splitlines()[-1][:120])


def teste_coleta_fontes():
    """Coleta de fontes: pacote/pool x serial tem de dar o MESMO retrato.

    Vacina da rodada 17: serializar o set de codigos mudava a ORDEM DE
    ITERACAO e o programa subsetado saia diferente.
    """
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_coleta_fontes.py")])
    ok = rc == 0 and "TUDO OK" in saida
    return item("coleta de fontes (pool x serial)", ok,
                "" if ok else saida.strip().splitlines()[-1][:120])


def teste_dpi_pacotes():
    """DPI efetivo: pacote (pool) x serial, com Form/Matrix/Resources."""
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_dpi_pacotes.py")])
    ok = rc == 0 and "TUDO OK" in saida
    return item("DPI efetivo (pacote x serial)", ok,
                "" if ok else saida.strip().splitlines()[-1][:120])


def teste_executavel():
    """Processos no .exe: freeze_support no entrypoint e o off do portatil."""
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_executavel.py")])
    ok = rc == 0 and "TUDO OK" in saida
    return item("executavel (freeze_support / onefile)", ok,
                "" if ok else saida.strip().splitlines()[-1][:120])


def teste_progresso():
    """Janela única do --avisar (fase, barra, cronômetro) e console oculta."""
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_progresso.py")])
    ok = rc == 0 and "TUDO OK" in saida
    return item("progresso (janela única / console oculta)", ok,
                "" if ok else saida.strip().splitlines()[-1][:120])


def teste_menu_contexto():
    """Atalho do Explorer -> cli -> commands.split -> motor pikepdf novo."""
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_menu_contexto.py")])
    ok = rc == 0 and "TUDO OK" in saida
    return item("menu de contexto (atalho -> motor split)", ok,
                "" if ok else saida.strip().splitlines()[-1][:120])


def teste_menu_migracao():
    """Menu de contexto: migração do app (diff) e paridade com o instalador."""
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_menu_migracao.py")])
    ok = rc == 0 and "TUDO OK" in saida
    return item("menu (migração x instalador / PATH)", ok,
                "" if ok else saida.strip().splitlines()[-1][:120])


def teste_updater_ui():
    """Rótulo do check de atualização não pode ficar preso em "verificando…"."""
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_updater_ui.py")])
    ok = rc == 0 and "TUDO OK" in saida
    return item("updater (rótulo do check)", ok,
                "" if ok else saida.strip().splitlines()[-1][:120])


def teste_mapa():
    """Mapa de módulos (MODULE-MAP.md, AGENTS.md, .ignore e contrato)."""
    rc1, s1 = roda([PY, os.path.join(RAIZ, "scripts", "check_module_map.py")])
    if rc1 != 0:
        linhas = s1.strip().splitlines()
        return item("mapa de módulos (MODULE-MAP + AGENTS)", False,
                    linhas[0][:120] if linhas else "rc=%d" % rc1)
    rc2, s2 = roda([PY, os.path.join(RAIZ, "tests", "test_module_map.py")])
    ok = rc2 == 0 and "TUDO OK" in s2
    linhas = s2.strip().splitlines()
    return item("mapa de módulos (MODULE-MAP + AGENTS)", ok,
                "" if ok else (linhas[-1][:120] if linhas else "rc=%d" % rc2))


def teste_paridade_lab():
    """Tamanho + texto + render no documento de estresse (lab/processo.pdf)."""
    rc, saida = roda([PY, os.path.join(RAIZ, "tests", "test_paridade_lab.py")],
                     timeout=3600)
    # a saida mistura stdout e stderr (fontTools avisa bastante): procurar a
    # linha de veredito em vez de confiar na ultima.
    m = re.search(r"(\d+)/(\d+) combinacoes do documento de estresse com problema",
                  saida)
    ok = rc == 0 and m is not None and m.group(1) == "0"
    detalhe = (m.group(0) if m
               else (saida.strip().splitlines()[-1][:120] if saida.strip() else ""))
    return item("paridade no documento de estresse", ok, detalhe)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lab", default=LAB_PADRAO)
    ap.add_argument("--max-difs", type=int, default=0,
                    help="teto de combinacoes com diferenca estrutural (0 = exige paridade total)")
    args = ap.parse_args()

    print("== verificacao do compressor ==  (%s)" % RAIZ)
    resultados = [teste_mapa(), teste_niveis(), teste_exit_code(), teste_cli(), teste_launcher(),
                  teste_consolidacao(), teste_cmap_truetype(), teste_coleta_fontes(),
                  teste_dpi_pacotes(),
                  teste_executavel(), teste_progresso(), teste_menu_contexto(),
                  teste_menu_migracao(),
                  teste_updater_ui(),
                  teste_paridade_lab()]
    par_ok, _n_difs = teste_paridade(args.lab, args.max_difs)
    resultados.append(par_ok)

    ok = all(bool(r) for r in resultados)
    print("\n%s" % ("PASS — tudo dentro do esperado" if ok else "FAIL — ver itens acima"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
