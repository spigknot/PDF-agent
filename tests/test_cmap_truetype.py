"""Vacina de regressao: cmap de fontes TrueType simples (ISO 32000-1 §9.6.6.4).

Bug corrigido:
  _merge_subset_fontes tratava fontes com /Encoding /WinAnsiEncoding como
  simbolicas e gravava SOMENTE cmap (3,0) (Windows Symbol, 0xF000+codigo),
  apagando cmap (3,1) (Microsoft Unicode). Leitores estritos (Adobe Acrobat,
  Edge Acrobat, Firefox/PDF.js) deixavam todo o texto INVISIVEL (embora
  selecionavel), enquanto MuPDF fazia fallback e escondia o defeito.

Contrato verificado aqui:
  1. TrueType simples COM /Encoding (/WinAnsiEncoding): cmap DEVE ter (3,1)
     com os Unicodes reais (ex.: 0x41='A', 0xE7='ç'), NUNCA (3,0) solitario.
  2. TrueType simples SEM /Encoding (simbolica, Flags=4): cmap DEVE ter (3,0)
     com 0xF000+codigo.
  3. PDF misto (uma copia com /WinAnsiEncoding e outra sem /Encoding da mesma
     fonte): ficam em grupos separados e cada uma preserva seu cmap correto.
"""
import io
import os
import sys
import tempfile
import zlib

import pikepdf
from pikepdf import Array, Dictionary, Name
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import compress  # noqa: E402


def _acha_ttf():
    for cand in (
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibri.ttf",
        r"C:\Windows\Fonts\times.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if os.path.exists(cand):
            return cand
    raise RuntimeError("nenhuma fonte TTF encontrada para o teste")


def _ttf_simbolica(raw_ttf, codigos):
    """Cria uma copia simbolica (apenas cmap 3,0 com 0xF000+codigo)."""
    tt = TTFont(io.BytesIO(raw_ttf))
    cm = tt.getBestCmap() or {}
    sub = CmapSubtable.newSubtable(4)
    sub.platformID, sub.platEncID, sub.language = 3, 0, 0
    sub.cmap = {}
    for c in codigos:
        gn = cm.get(c)
        if gn:
            sub.cmap[0xF000 + c] = gn
    tt["cmap"].tables = [sub]
    buf = io.BytesIO()
    tt.save(buf)
    return buf.getvalue()


def _cria_pdf_fonte(caminho, fontes_spec):
    """fontes_spec: lista de (nome_res, basefont, raw_ttf, encoding_ou_None, flags, texto_bytes)."""
    pdf = pikepdf.new()
    font_dict = Dictionary()
    linhas = []
    y = 760
    for res_name, basefont, raw_ttf, enc, flags, texto in fontes_spec:
        st = pdf.make_stream(zlib.compress(raw_ttf, 9))
        st[Name("/Filter")] = Name("/FlateDecode")
        st[Name("/Length1")] = len(raw_ttf)
        fd = pdf.make_indirect(Dictionary(
            Type=Name("/FontDescriptor"),
            FontName=Name(basefont),
            Flags=flags,
            FontBBox=Array([-200, -200, 1000, 1000]),
            ItalicAngle=0,
            Ascent=800,
            Descent=-200,
            CapHeight=700,
            StemV=80,
            FontFile2=st,
        ))
        fo = Dictionary(
            Type=Name("/Font"),
            Subtype=Name("/TrueType"),
            BaseFont=Name(basefont),
            FirstChar=32,
            LastChar=255,
            Widths=Array([500] * (255 - 32 + 1)),
            FontDescriptor=fd,
        )
        if enc is not None:
            fo[Name("/Encoding")] = Name(enc)
        font_dict[Name(res_name)] = pdf.make_indirect(fo)
        hx = texto.hex().upper()
        linhas.append(f"BT {res_name} 14 Tf 50 {y} Td <{hx}> Tj ET")
        y -= 30
    contents = pdf.make_stream("\n".join(linhas).encode("ascii"))
    page = Dictionary(
        Type=Name("/Page"),
        MediaBox=Array([0, 0, 595, 842]),
        Resources=Dictionary(Font=font_dict),
        Contents=contents,
    )
    pdf.pages.append(pikepdf.Page(page))
    pdf.save(caminho)
    pdf.close()


def _cmaps_da_fonte(pdf, res_name):
    fo = pdf.pages[0].Resources["/Font"][Name(res_name)]
    fd = fo["/FontDescriptor"]
    raw = fd["/FontFile2"].read_bytes()
    tt = TTFont(io.BytesIO(raw))
    return [(t.platformID, t.platEncID, dict(t.cmap)) for t in tt["cmap"].tables]


def test_winansi_gera_cmap_3_1():
    raw = open(_acha_ttf(), "rb").read()
    texto = "Ola Acen\xe7\xe3o 123".encode("cp1252")
    with tempfile.TemporaryDirectory(prefix="cpdf_cmap_") as tmp:
        src = os.path.join(tmp, "in.pdf")
        dst = os.path.join(tmp, "out.pdf")
        _cria_pdf_fonte(src, [("/F1", "/ABCDEF+ArialMT", raw, "/WinAnsiEncoding", 32, texto)])
        compress.comprimir(src, dst, "recommended", log=lambda m: None)
        pdf = pikepdf.open(dst)
        cmaps = _cmaps_da_fonte(pdf, "/F1")
        pdf.close()
        plat_encs = [(p, e) for p, e, _ in cmaps]
        assert (3, 1) in plat_encs, f"Esperado cmap (3,1) para /WinAnsiEncoding, veio {plat_encs}"
        assert (3, 0) not in plat_encs, f"Proibido cmap (3,0) em fonte /WinAnsiEncoding: {plat_encs}"
        cm31 = next(m for p, e, m in cmaps if (p, e) == (3, 1))
        for ch in ("O", "l", "a", "A", "c", "e", "n", "\u00e7", "\u00e3", "1", "2", "3"):
            assert ord(ch) in cm31, f"Unicode U+{ord(ch):04X} ({ch!r}) ausente no cmap (3,1)"


def test_simbolica_sem_encoding_gera_cmap_3_0():
    raw = open(_acha_ttf(), "rb").read()
    texto = b"ABC 123"
    sym_raw = _ttf_simbolica(raw, set(texto))
    with tempfile.TemporaryDirectory(prefix="cpdf_cmap_sym_") as tmp:
        src = os.path.join(tmp, "in.pdf")
        dst = os.path.join(tmp, "out.pdf")
        _cria_pdf_fonte(src, [("/F1", "/ABCDEF+BookAntiqua", sym_raw, None, 4, texto)])
        compress.comprimir(src, dst, "recommended", log=lambda m: None)
        pdf = pikepdf.open(dst)
        cmaps = _cmaps_da_fonte(pdf, "/F1")
        pdf.close()
        plat_encs = [(p, e) for p, e, _ in cmaps]
        assert (3, 0) in plat_encs, f"Esperado cmap (3,0) para fonte simbolica, veio {plat_encs}"
        cm30 = next(m for p, e, m in cmaps if (p, e) == (3, 0))
        for b in set(texto):
            assert (0xF000 + b) in cm30, f"Codigo 0x{0xF000 + b:04X} ausente no cmap (3,0)"


def test_misto_simbolica_e_winansi_nao_se_misturam():
    raw = open(_acha_ttf(), "rb").read()
    texto = b"ABC 123"
    sym_raw = _ttf_simbolica(raw, set(texto))
    with tempfile.TemporaryDirectory(prefix="cpdf_cmap_mix_") as tmp:
        src = os.path.join(tmp, "in.pdf")
        dst = os.path.join(tmp, "out.pdf")
        _cria_pdf_fonte(src, [
            ("/F1", "/AAAAAA+ArialMT", raw, "/WinAnsiEncoding", 32, texto),
            ("/F2", "/BBBBBB+ArialMT", sym_raw, None, 4, texto),
        ])
        compress.comprimir(src, dst, "recommended", log=lambda m: None)
        pdf = pikepdf.open(dst)
        cm1 = [(p, e) for p, e, _ in _cmaps_da_fonte(pdf, "/F1")]
        cm2 = [(p, e) for p, e, _ in _cmaps_da_fonte(pdf, "/F2")]
        pdf.close()
        assert (3, 1) in cm1 and (3, 0) not in cm1, f"/F1 WinAnsi contaminada: {cm1}"
        assert (3, 0) in cm2, f"/F2 simbolica perdeu (3,0): {cm2}"


def main():
    test_winansi_gera_cmap_3_1()
    test_simbolica_sem_encoding_gera_cmap_3_0()
    test_misto_simbolica_e_winansi_nao_se_misturam()
    print("TUDO OK")


if __name__ == "__main__":
    main()
