"""Gera os ícones dos botões das seções do menu de contexto.

- `btn_comprimir.png`: squircle índigo moderno com setas convergentes.
- `btn_dividir.png`: squircle teal moderno com páginas separadas por linha de corte.

Renderizado em supersampling 4x (240x240 -> 60x60 LANCZOS) com preenchimento
quase total para que o botão tenha exatamente o tamanho do ícone.

Uso: python scripts/make_menu_icons.py
"""
import os

from PIL import Image, ImageDraw

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "assets")
os.makedirs(PASTA, exist_ok=True)

FINAL = 60
ESCALA = 4
S = FINAL * ESCALA  # 240x240 para antialiasing limpo


def _lerp(a, b, t):
    return int(round(a + (b - a) * t))


def _squircle(cor_topo, cor_base, raio=56, margem=2):
    """Fundo arredondado com gradiente diagonal suave e brilho interno limpo."""
    grad = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    px = grad.load()
    denom = float(2 * (S - 1))
    for y in range(S):
        for x in range(S):
            t = (x * 0.45 + y * 1.55) / denom
            t = max(0.0, min(1.0, t))
            px[x, y] = (
                _lerp(cor_topo[0], cor_base[0], t),
                _lerp(cor_topo[1], cor_base[1], t),
                _lerp(cor_topo[2], cor_base[2], t),
                255,
            )

    mascara = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(mascara)
    md.rounded_rectangle((margem, margem, S - 1 - margem, S - 1 - margem),
                         radius=raio, fill=255)

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mascara)

    # destaque interno sutil via alpha_composite (sem halo na borda)
    brilho = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(brilho)
    bd.rounded_rectangle((margem + 4, margem + 4, S - 5 - margem, S - 5 - margem),
                         radius=raio - 4, outline=(255, 255, 255, 48), width=4)
    return Image.alpha_composite(img, brilho)


def _seta_vertical(draw, cx, y_inicio, y_ponta, cor, espessura=16, asa=26):
    """Seta limpa vertical com pontas arredondadas (estilo Lucide/Fluent)."""
    direcao = 1 if y_ponta > y_inicio else -1
    y_haste_fim = y_ponta - direcao * 6
    draw.line([(cx, y_inicio), (cx, y_haste_fim)], fill=cor, width=espessura)
    r = espessura // 2
    draw.ellipse((cx - r, y_inicio - r, cx + r, y_inicio + r), fill=cor)
    # chevron na ponta
    y_asa = y_ponta - direcao * asa
    draw.line([(cx - asa, y_asa), (cx, y_ponta), (cx + asa, y_asa)],
              fill=cor, width=espessura, joint="curve")
    for px, py in ((cx - asa, y_asa), (cx + asa, y_asa), (cx, y_ponta)):
        draw.ellipse((px - r, py - r, px + r, py + r), fill=cor)


def comprimir():
    """Ícone de compressão: duas setas verticais convergindo para a barra central."""
    img = _squircle((79, 70, 229), (49, 46, 179))  # índigo vibrante
    d = ImageDraw.Draw(img)
    branco = (255, 255, 255, 255)
    suave = (255, 255, 255, 190)
    cx = S // 2

    # barra central (documento comprimido, via alpha_composite)
    camada = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cd = ImageDraw.Draw(camada)
    cd.rounded_rectangle((46, cx - 9, S - 46, cx + 9), radius=9, fill=suave)
    img = Image.alpha_composite(img, camada)
    d = ImageDraw.Draw(img)
    # seta de cima apontando para baixo
    _seta_vertical(d, cx, 40, cx - 26, branco, espessura=16, asa=26)
    # seta de baixo apontando para cima
    _seta_vertical(d, cx, S - 40, cx + 26, branco, espessura=16, asa=26)

    return img.resize((FINAL, FINAL), Image.Resampling.LANCZOS)


def dividir():
    """Ícone de divisão: duas páginas separadas por linha de corte tracejada."""
    img = _squircle((13, 148, 136), (15, 118, 110))  # teal moderno
    d = ImageDraw.Draw(img)
    branco = (255, 255, 255, 255)
    suave = (255, 255, 255, 175)
    cx = S // 2

    # duas metades de página (esquerda e direita)
    d.rounded_rectangle((32, 54, cx - 20, S - 54), radius=14,
                        outline=branco, width=11)
    d.rounded_rectangle((cx + 20, 54, S - 32, S - 54), radius=14,
                        outline=branco, width=11)
    # linhas sutis de conteúdo dentro das metades (via alpha_composite)
    camada = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cd = ImageDraw.Draw(camada)
    for y in (92, 120, 148):
        cd.rounded_rectangle((52, y - 4, cx - 36, y + 4), radius=4, fill=suave)
        cd.rounded_rectangle((cx + 36, y - 4, S - 52, y + 4), radius=4, fill=suave)
    img = Image.alpha_composite(img, camada)
    d = ImageDraw.Draw(img)
    # linha de corte vertical tracejada no centro
    for y in range(40, S - 44, 38):
        d.rounded_rectangle((cx - 5, y, cx + 5, y + 20), radius=5, fill=branco)

    return img.resize((FINAL, FINAL), Image.Resampling.LANCZOS)


def main():
    for nome, img in (("btn_comprimir.png", comprimir()),
                      ("btn_dividir.png", dividir())):
        caminho = os.path.join(PASTA, nome)
        img.save(caminho, optimize=True)
        print("%-20s %dx%d  %6d B" % (nome, img.width, img.height,
                                      os.path.getsize(caminho)))


if __name__ == "__main__":
    main()
