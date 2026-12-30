"""menu — tela única compacta em seções do botão direito: Comprimir e Dividir.

O registro (instalador/PDFagent.iss) tem UM item "PDFagent" que chama
`PDFagent.exe menu "%1"`. A janela abre direto com uma seção por ferramenta
(extensível para novas seções no futuro), sem telas intermediárias:

  • Seção Comprimir: botão-ícone + dropdown de nível (Baixo / Médio / Alto; padrão Médio).
  • Seção Dividir:   botão-ícone + limite em MB (1,6) + Comprimir antes + nível.

Clicar no botão de qualquer seção dispara a operação direto na tela de progresso.
O motor é o mesmo de sempre: `compress._in_place` e `commands.split.dividir`.
"""
import os
import queue
import sys
import threading
import time

# rodar `python commands/menu.py` direto poe commands/ no sys.path; a raiz
# do repo (onde vivem compress.py e progresso.py) precisa estar lá também
_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _RAIZ not in sys.path:
    sys.path.insert(0, _RAIZ)

#: valores internos aceitos pelo motor / CLI
NIVEIS = ("low", "recommended", "extreme")

#: pares (valor interno, rótulo exibido na UI)
NIVEL_OPCOES = (
    ("low", "Baixo"),
    ("recommended", "Médio"),
    ("extreme", "Alto"),
)
NIVEL_PARA_ROTULO = dict(NIVEL_OPCOES)
ROTULO_PARA_NIVEL = {rotulo: valor for valor, rotulo in NIVEL_OPCOES}
ROTULOS_NIVEL = tuple(rotulo for _, rotulo in NIVEL_OPCOES)


def _progresso():
    import progresso

    return progresso


def valida_limite_mb(texto):
    """'1,6' | '1.6' -> 1.6. Rejeita absurdos (piso/teto de progresso.py)."""
    pg = _progresso()
    try:
        valor = float(str(texto).replace(",", "."))
    except (TypeError, ValueError):
        raise ValueError("informe o limite em MB (ex.: 1,6)")
    if not pg.LIMITE_MINIMO_MB <= valor <= pg.LIMITE_MAXIMO_MB:
        raise ValueError("use de %.1f a %.0f MB"
                         % (pg.LIMITE_MINIMO_MB, pg.LIMITE_MAXIMO_MB))
    return valor


def executar_compressao(entrada, nivel, log):
    """Comprime no lugar via o mesmo `_in_place` do menu antigo."""
    import compress
    from types import SimpleNamespace

    if nivel not in NIVEIS:
        raise ValueError("nível inválido: %s" % nivel)
    return compress._in_place([entrada], SimpleNamespace(nivel=nivel), log)


def executar_divisao(entrada, limite_mb, comprimir, nivel, log):
    """Divide via o mesmo `dividir` do motor pikepdf. Devolve (ok, mensagem)."""
    from commands import split as splitmod

    if nivel not in NIVEIS:
        raise ValueError("nível inválido: %s" % nivel)
    limite = int(round(limite_mb * 1048576))
    rotulo = NIVEL_PARA_ROTULO.get(nivel, nivel)
    log("dividindo %s (limite %.1f MB, compressão %s)"
        % (os.path.basename(entrada), limite_mb,
           rotulo if comprimir else "desligada"))
    try:
        r = splitmod.dividir(entrada, limite, comprimir=comprimir,
                             nivel=nivel, destino=None, log=log)
    except Exception as ex:
        return False, "falha ao dividir: %s" % ex
    if r["precisa_dividir"]:
        msg = "%d arquivo(s) gerado(s) com limite de %.1f MB" % (
            len(r["partes"]), limite_mb)
    elif r["partes"]:
        msg = ("não precisou dividir; comprimido salvo em %s"
               % os.path.basename(r["partes"][0]))
    else:
        msg = "não precisou dividir (já cabe em %.1f MB)" % limite_mb
    partes = "\n".join("• " + os.path.basename(c) for c in r["partes"])
    return True, msg + (("\n\n" + partes) if partes else "")


def _icone_app():
    pg = _progresso()
    return pg._icone()


def _png(nome):
    """PhotoImage de assets/<nome> (frozen ou fonte); None se ausente."""
    try:
        import tkinter as tk
    except Exception:
        return None
    candidatos = []
    if getattr(sys, "frozen", False):
        candidatos.append(os.path.join(getattr(sys, "_MEIPASS", ""), nome))
        candidatos.append(os.path.join(os.path.dirname(sys.executable), nome))
    candidatos.append(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "..", "assets", nome))
    for caminho in candidatos:
        if caminho and os.path.exists(caminho):
            try:
                return tk.PhotoImage(file=caminho)
            except Exception:
                return None
    return None


def _resumo_arquivo(entrada, max_nome=34):
    nome = os.path.basename(entrada)
    if len(nome) > max_nome:
        nome = nome[:max_nome - 1].rstrip() + "…"
    try:
        tamanho = os.path.getsize(entrada) / 1048576.0
        return "%s  ·  %.1f MB" % (nome, tamanho)
    except OSError:
        return nome


class Janela:
    COR_FUNDO = "#F5F7FB"
    COR_CARTAO = "#FFFFFF"
    COR_BORDA = "#E2E8F0"
    COR_TEXTO = "#0F172A"
    COR_SUB = "#64748B"
    COR_ACENTO = "#4F46E5"
    COR_ACENTO_DIV = "#0D9488"
    COR_ACENTO_FG = "#FFFFFF"
    COR_ERRO = "#B42318"

    def __init__(self, entrada):
        import tkinter as tk
        from tkinter import ttk

        self.entrada = entrada
        self.fila = queue.Queue()
        self.ocupado = False
        self.trabalhando = False
        self.resultado = 2
        self.t0 = None
        self.tempo_total = None
        self.fracao_com_compressao = False

        self._tk = tk
        self._ttk = ttk
        self.raiz = tk.Tk()
        self.raiz.title("PDFagent")
        icone = _icone_app()
        if icone:
            try:
                self.raiz.iconbitmap(icone)
            except Exception:
                pass
        self.raiz.resizable(False, False)
        self.raiz.configure(bg=self.COR_FUNDO)
        try:
            self.raiz.attributes("-topmost", True)
        except Exception:
            pass
        self.raiz.protocol("WM_DELETE_WINDOW", self._fechar)
        self.raiz.bind("<Escape>", lambda _e: self._fechar())

        pg = _progresso()
        self.nivel_c = tk.StringVar(value="recommended")
        self.nivel_c_rotulo = tk.StringVar(value=NIVEL_PARA_ROTULO["recommended"])
        self.limite = tk.StringVar(value="%.1f" % pg.LIMITE_PADRAO_MB)
        self.chk_comprimir = tk.BooleanVar(value=False)
        self.nivel_d = tk.StringVar(value="recommended")
        self.nivel_d_rotulo = tk.StringVar(value=NIVEL_PARA_ROTULO["recommended"])

        self._liga_nivel(self.nivel_c, self.nivel_c_rotulo)
        self._liga_nivel(self.nivel_d, self.nivel_d_rotulo)

        self._configura_estilo()

        topo = tk.Frame(self.raiz, bg=self.COR_FUNDO)
        topo.pack(fill="x", padx=12, pady=(10, 0))
        tk.Label(topo, text=_resumo_arquivo(entrada), bg=self.COR_FUNDO,
                 fg=self.COR_SUB, font=("Segoe UI", 9)).pack(side="left")
        self.lbl_tempo = tk.Label(topo, text="", bg=self.COR_FUNDO,
                                  fg=self.COR_SUB, font=("Consolas", 9))
        self.lbl_tempo.pack(side="right", padx=(8, 0))

        self.corpo = tk.Frame(self.raiz, bg=self.COR_FUNDO)
        self.corpo.pack(fill="both", expand=True, padx=12, pady=(8, 12))

        self._img_comprimir = _png("btn_comprimir.png")
        self._img_dividir = _png("btn_dividir.png")

        self._tela_escolha()

    def _liga_nivel(self, var_valor, var_rotulo):
        """Mantém sincronizados o valor interno (low/recommended/extreme) e o rótulo."""
        trava = [False]

        def do_rotulo(*_):
            if trava[0]:
                return
            trava[0] = True
            try:
                val = ROTULO_PARA_NIVEL.get(var_rotulo.get())
                if val:
                    var_valor.set(val)
            finally:
                trava[0] = False

        def do_valor(*_):
            if trava[0]:
                return
            trava[0] = True
            try:
                rot = NIVEL_PARA_ROTULO.get(var_valor.get())
                if rot:
                    var_rotulo.set(rot)
            finally:
                trava[0] = False

        var_rotulo.trace_add("write", do_rotulo)
        var_valor.trace_add("write", do_valor)

    def _configura_estilo(self):
        estilo = self._ttk.Style(self.raiz)
        try:
            estilo.theme_use("clam")
        except Exception:
            pass
        estilo.configure("TFrame", background=self.COR_FUNDO)
        estilo.configure("Card.TFrame", background=self.COR_CARTAO)
        estilo.configure("TLabel", background=self.COR_FUNDO,
                         foreground=self.COR_TEXTO, font=("Segoe UI", 9))
        estilo.configure("Card.TLabel", background=self.COR_CARTAO,
                         foreground=self.COR_SUB, font=("Segoe UI", 9))
        estilo.configure("Card.TCheckbutton", background=self.COR_CARTAO,
                         foreground=self.COR_TEXTO, font=("Segoe UI", 9))
        estilo.map("Card.TCheckbutton",
                   background=[("active", self.COR_CARTAO)])
        estilo.configure("Card.TCombobox", fieldbackground="#F8FAFC",
                         background="#F8FAFC", foreground=self.COR_TEXTO,
                         bordercolor=self.COR_BORDA, arrowcolor=self.COR_SUB,
                         padding=(4, 2), font=("Segoe UI", 9))
        estilo.map("Card.TCombobox",
                   fieldbackground=[("readonly", "#F8FAFC"),
                                    ("disabled", "#F1F5F9")],
                   foreground=[("disabled", "#94A3B8")])
        estilo.configure("Card.TSpinbox", fieldbackground="#F8FAFC",
                         background="#F8FAFC", foreground=self.COR_TEXTO,
                         bordercolor=self.COR_BORDA, arrowcolor=self.COR_SUB,
                         padding=(4, 2), font=("Segoe UI", 9))
        estilo.configure("TProgressbar", troughcolor="#E2E8F0",
                         background=self.COR_ACENTO, thickness=8)

    # -- navegação ----------------------------------------------------------
    def _limpa_corpo(self):
        for filho in self.corpo.winfo_children():
            filho.destroy()

    def _ajusta_janela(self):
        self.raiz.geometry("")
        self.raiz.update_idletasks()

    def _fechar(self):
        if self.ocupado:
            return
        try:
            self.raiz.destroy()
        except Exception:
            pass

    # -- tela única em seções (extensível) ----------------------------------
    def _cria_secao(self, pai, titulo, cor_hover, imagem, reserva, comando):
        """Cria uma seção compacta com título, botão justo ao ícone e área de opções."""
        tk = self._tk
        card = tk.Frame(pai, bg=self.COR_CARTAO,
                        highlightbackground=self.COR_BORDA,
                        highlightcolor=cor_hover,
                        highlightthickness=1, padx=12, pady=10)

        tk.Label(card, text=titulo, bg=self.COR_CARTAO, fg=self.COR_TEXTO,
                 font=("Segoe UI Semibold", 10)).pack(anchor="center")

        if imagem is not None:
            btn = tk.Button(card, image=imagem, bg=self.COR_CARTAO,
                            activebackground=self.COR_CARTAO,
                            relief="flat", bd=0, highlightthickness=0,
                            padx=0, pady=0, cursor="hand2", command=comando)
        else:
            btn = tk.Button(card, text=reserva, bg=cor_hover,
                            fg=self.COR_ACENTO_FG, activebackground=cor_hover,
                            activeforeground=self.COR_ACENTO_FG,
                            relief="flat", bd=0, highlightthickness=0,
                            padx=10, pady=4, font=("Segoe UI Emoji", 22),
                            cursor="hand2", command=comando)
        btn.pack(pady=(6, 8))
        btn.bind("<Enter>", lambda _e: card.configure(highlightbackground=cor_hover))
        btn.bind("<Leave>", lambda _e: card.configure(highlightbackground=self.COR_BORDA))

        opcoes = tk.Frame(card, bg=self.COR_CARTAO)
        opcoes.pack(fill="x")
        return card, btn, opcoes

    def _secao_comprimir(self, pai):
        tk, ttk = self._tk, self._ttk
        card, btn, opcoes = self._cria_secao(
            pai, "Comprimir", self.COR_ACENTO,
            self._img_comprimir, "🗜", self._vai_comprimir)
        self.btn_comprimir = btn

        linha = tk.Frame(opcoes, bg=self.COR_CARTAO)
        linha.pack(anchor="center")
        tk.Label(linha, text="Nível", bg=self.COR_CARTAO, fg=self.COR_SUB,
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, 6))
        self.cmb_nivel_c = ttk.Combobox(
            linha, values=ROTULOS_NIVEL, state="readonly", width=7,
            textvariable=self.nivel_c_rotulo, style="Card.TCombobox")
        self.cmb_nivel_c.pack(side="left")
        return card

    def _secao_dividir(self, pai):
        tk, ttk = self._tk, self._ttk
        card, btn, opcoes = self._cria_secao(
            pai, "Dividir", self.COR_ACENTO_DIV,
            self._img_dividir, "✂", self._vai_dividir)
        self.btn_dividir = btn

        linha1 = tk.Frame(opcoes, bg=self.COR_CARTAO)
        linha1.pack(anchor="center")
        tk.Label(linha1, text="Máx.", bg=self.COR_CARTAO, fg=self.COR_SUB,
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, 5))
        self.spin_limite = ttk.Spinbox(
            linha1, from_=1.0, to=2000.0, increment=0.1, format="%.1f",
            width=5, textvariable=self.limite, style="Card.TSpinbox")
        self.spin_limite.pack(side="left")
        tk.Label(linha1, text="MB", bg=self.COR_CARTAO, fg=self.COR_SUB,
                 font=("Segoe UI", 9)).pack(side="left", padx=(4, 0))

        linha2 = tk.Frame(opcoes, bg=self.COR_CARTAO)
        linha2.pack(anchor="center", pady=(6, 0))
        self.chk_dividir_comprimir = ttk.Checkbutton(
            linha2, text="Comprimir", variable=self.chk_comprimir,
            command=self._alterna_niveis, style="Card.TCheckbutton")
        self.chk_dividir_comprimir.pack(side="left")
        self.cmb_nivel_d = ttk.Combobox(
            linha2, values=ROTULOS_NIVEL, state="disabled", width=6,
            textvariable=self.nivel_d_rotulo, style="Card.TCombobox")
        self.cmb_nivel_d.pack(side="left", padx=(6, 0))
        self._alterna_niveis()
        return card

    def _tela_escolha(self):
        self._limpa_corpo()
        self.grade = self._tk.Frame(self.corpo, bg=self.COR_FUNDO)
        self.grade.pack(fill="both", expand=True)

        construtores = (self._secao_comprimir, self._secao_dividir)
        self.secoes = []
        for col, monta in enumerate(construtores):
            card = monta(self.grade)
            padx = (0, 8) if col < len(construtores) - 1 else (0, 0)
            card.grid(row=0, column=col, sticky="nsew", padx=padx)
            self.secoes.append(card)

        self._ajusta_janela()

    def _alterna_niveis(self):
        if self.chk_comprimir.get():
            self.cmb_nivel_d.configure(state="readonly")
        else:
            self.cmb_nivel_d.configure(state="disabled")

    # -- progresso ----------------------------------------------------------
    def _vai_comprimir(self):
        nivel = self.nivel_c.get()
        self.fracao_com_compressao = False
        self._tela_progresso(
            lambda log: executar_compressao(self.entrada, nivel, log))

    def _vai_dividir(self):
        try:
            limite_mb = valida_limite_mb(self.limite.get())
        except ValueError as ex:
            self._aviso_linha(str(ex))
            return
        comprimir = bool(self.chk_comprimir.get())
        nivel = self.nivel_d.get()
        self.fracao_com_compressao = comprimir
        self._tela_progresso(
            lambda log: executar_divisao(self.entrada, limite_mb,
                                         comprimir, nivel, log))

    def _aviso_linha(self, msg):
        tk = self._tk
        aviso = getattr(self, "_aviso", None)
        if aviso is None or not aviso.winfo_exists():
            aviso = tk.Label(self.corpo, text="", bg=self.COR_FUNDO,
                             fg=self.COR_ERRO, font=("Segoe UI", 9),
                             wraplength=360)
            aviso.pack(anchor="w", pady=(6, 0))
            self._aviso = aviso
        aviso.configure(text=msg)
        self._ajusta_janela()

    def _tela_progresso(self, trabalho):
        tk, ttk = self._tk, self._ttk

        self._limpa_corpo()
        self.raiz.geometry("460x260")
        self.barra = ttk.Progressbar(self.corpo, mode="determinate",
                                     maximum=100)
        self.barra.pack(fill="x", pady=(2, 0))
        self.lbl_msg = tk.Label(self.corpo, text="preparando…",
                                bg=self.COR_FUNDO, fg=self.COR_TEXTO,
                                font=("Segoe UI", 9), wraplength=430,
                                justify="left")
        self.lbl_msg.pack(anchor="w", pady=(8, 0))
        self.txt_fim = tk.Text(self.corpo, height=6, wrap="word",
                               relief="flat", bg=self.COR_CARTAO,
                               fg=self.COR_TEXTO, padx=8, pady=6,
                               highlightbackground=self.COR_BORDA,
                               highlightthickness=1, font=("Segoe UI", 9))
        self.txt_fim.configure(state="disabled")
        self.txt_fim.pack(fill="both", expand=True, pady=(8, 0))
        self.btn_fechar = tk.Button(self.corpo, text="Fechar",
                                    bg=self.COR_CARTAO, fg=self.COR_TEXTO,
                                    highlightbackground=self.COR_BORDA,
                                    highlightthickness=1, relief="flat",
                                    padx=14, pady=5, font=("Segoe UI", 9),
                                    state="disabled", command=self._fechar)
        self.btn_fechar.pack(anchor="e", pady=(8, 0))

        self.ocupado = True
        self.trabalhando = True
        self.t0 = time.monotonic()
        self._trabalho = trabalho
        threading.Thread(target=self._roda, daemon=True).start()
        self.raiz.after(80, self._drena)

    def _roda(self):
        try:
            ok, mensagem = self._trabalho(self.log)
        except SystemExit as ex:
            ok = not ex.code
            mensagem = "concluído" if ok else "falhou (código %s)" % ex.code
        except Exception as ex:                       # noqa: BLE001
            ok, mensagem = False, "erro: %s" % ex
        self.fila.put(("fim", (ok, mensagem, not ok)))

    def log(self, msg):
        self.fila.put(("log", str(msg)))

    def _fracao_linha(self, msg):
        import re

        pg = _progresso()
        base = pg._fracao(msg)
        if base is not None:
            if self.fracao_com_compressao:
                return base * 0.4
            return base
        m = re.match(r"dividindo:\s*(\d+)\s*/\s*(\d+)", msg)
        if m:
            feito, total = int(m.group(1)), max(1, int(m.group(2)))
            piso = 0.4 if self.fracao_com_compressao else 0.0
            return piso + (1.0 - piso) * min(1.0, feito / total)
        return None

    def _drena(self):
        pg = _progresso()
        try:
            while True:
                tipo, dado = self.fila.get_nowait()
                if tipo == "log":
                    fracao = self._fracao_linha(dado)
                    if fracao is not None:
                        self.barra["value"] = fracao * 100
                    self.lbl_msg.configure(text=dado[:160])
                elif tipo == "fim":
                    ok, mensagem, erro = dado
                    self.ocupado = False
                    self.trabalhando = False
                    self.tempo_total = time.monotonic() - self.t0
                    self.lbl_tempo.configure(
                        text="tempo total: " + pg._fmt(self.tempo_total))
                    self.barra["value"] = 100 if ok else self.barra["value"]
                    self.lbl_msg.configure(text="concluído" if ok else "falhou")
                    self.txt_fim.configure(state="normal")
                    self.txt_fim.delete("1.0", "end")
                    self.txt_fim.insert(
                        "end", "%s\n\ntempo: %s" % (mensagem,
                                                   pg._fmt(self.tempo_total)))
                    self.txt_fim.configure(
                        state="disabled",
                        foreground=self.COR_ERRO if erro else "#13753b")
                    self.btn_fechar.configure(state="normal", cursor="hand2")
                    self.resultado = 0 if ok else 1
        except queue.Empty:
            pass
        if self.trabalhando and self.t0 is not None:
            self.lbl_tempo.configure(text=pg._fmt(time.monotonic() - self.t0))
        try:
            if self.raiz.winfo_exists():
                self.raiz.after(80, self._drena)
        except Exception:
            pass

    def executa(self):
        self.raiz.mainloop()
        return self.resultado


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(prog="PDFagent menu")
    ap.add_argument("entrada", help="PDF de entrada")
    ap.add_argument("--avisar", action="store_true",
                    help="compatibilidade com o registro antigo (ignorado)")
    args = ap.parse_args(argv)

    if not os.path.exists(args.entrada):
        print("arquivo não encontrado: %s" % args.entrada, file=sys.stderr)
        return 1
    # quem chega aqui pelo menu já está no formato novo; a checagem é barata e
    # conserta instalações em que só o diff do updater rodou
    try:
        import app as appmod
        appmod.migra_menu_contexto()
    except Exception:
        pass
    return Janela(args.entrada).executa()


if __name__ == "__main__":
    sys.exit(main())
