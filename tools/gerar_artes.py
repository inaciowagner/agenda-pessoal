"""Gera o kit visual da Agenda Pessoal (SVG + PNG + ICO).

Textos são convertidos em curvas (fontTools + Inter) para renderizar igual em
qualquer navegador, sem depender de fonte instalada.

Uso:  python tools/gerar_artes.py

Dependências (só de desenvolvimento, veja requirements-dev.txt):
  - fonttools e Pillow;
  - fonte Inter em OTF (pacote fonts-inter ou ~/.local/share/fonts/inter);
  - rsvg-convert (pacote librsvg2-bin) OU o pacote Python cairosvg.
"""
import io
import json
import shutil
import subprocess
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

SAIDA = Path(__file__).resolve().parent.parent / "app" / "static" / "img"
SAIDA.mkdir(parents=True, exist_ok=True)

DIRS_FONTE = [Path("/usr/share/fonts/opentype/inter"), Path.home() / ".local/share/fonts/inter",
              Path.home() / ".fonts/inter"]

# Paleta
ROXO_ESC = "#2E1A40"
ROXO = "#4B2A63"
ROXO_MED = "#5B2E86"
ROXO_CLA = "#6E4A8A"
LILAS = "#B48CD9"
LILAS_CLA = "#E4D8F1"
LILAS_FUNDO = "#F1EAF8"
AZUL, VERMELHO, VERDE, AMARELO = "#0D6EFD", "#DC3545", "#198754", "#FFC107"

def abrir_fonte(peso):
    for pasta in DIRS_FONTE:
        if (arq := pasta / f"Inter-{peso}.otf").exists():
            return TTFont(arq)
    raise SystemExit(f"Fonte Inter-{peso}.otf não encontrada em: {', '.join(map(str, DIRS_FONTE))}")


FONTES = {p: abrir_fonte(p) for p in ("ExtraBold", "Bold", "SemiBold", "Medium")}


def texto(s, peso, tamanho, x, y, cor, tracking=0.0, ancora="start"):
    """Retorna (<path>, largura) com o texto em curvas."""
    f = FONTES[peso]
    gs, cmap, upm = f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm
    esc = tamanho / upm
    nomes = [cmap[ord(c)] for c in s]
    avancos = [f["hmtx"][n][0] * esc + tracking for n in nomes]
    largura = sum(avancos) - tracking
    if ancora == "middle":
        x -= largura / 2
    elif ancora == "end":
        x -= largura
    pen = SVGPathPen(gs)
    cx = x
    for n, a in zip(nomes, avancos):
        gs[n].draw(TransformPen(pen, (esc, 0, 0, -esc, cx, y)))
        cx += a
    return f'<path fill="{cor}" d="{pen.getCommands()}"/>', largura


def svg(w, h, corpo, titulo=""):
    t = f"<title>{titulo}</title>" if titulo else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{titulo}">{t}{corpo}</svg>\n')


def salvar(nome, conteudo):
    (SAIDA / nome).write_text(conteudo, encoding="utf-8")


# ------------------------------------------------------------------ Ícone
def icone(p="i", raio=116):
    """Ícone 512x512: calendário com grade de dias nas cores da legenda."""
    P = ROXO_MED
    cores = [[P, P, VERMELHO], [P, VERDE, P], [AMARELO, P, P]]
    celulas = []
    for r, linha in enumerate(cores):
        for c, cor in enumerate(linha):
            x, y = 148 + c * 78, 202 + r * 78
            celulas.append(f'<rect x="{x}" y="{y}" width="60" height="60" rx="15" fill="{cor}"/>')
    return f'''
<defs>
  <linearGradient id="{p}bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#7C52A3"/><stop offset="1" stop-color="#2F1745"/>
  </linearGradient>
  <linearGradient id="{p}cd" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#F3EDF9"/>
  </linearGradient>
</defs>
<rect width="512" height="512" rx="{raio}" fill="url(#{p}bg)"/>
<rect x="92" y="130" width="328" height="316" rx="48" fill="#1E0F2C" opacity=".28"/>
<rect x="92" y="116" width="328" height="316" rx="48" fill="url(#{p}cd)"/>
<path d="M140 116h232a48 48 0 0 1 48 48v22H92v-22a48 48 0 0 1 48-48z" fill="{LILAS_CLA}"/>
<rect x="166" y="84" width="32" height="70" rx="16" fill="#FFFFFF"/>
<rect x="314" y="84" width="32" height="70" rx="16" fill="#FFFFFF"/>
<rect x="174" y="120" width="16" height="26" rx="8" fill="{ROXO_CLA}"/>
<rect x="322" y="120" width="16" height="26" rx="8" fill="{ROXO_CLA}"/>
{''.join(celulas)}
<path d="M320 389l11 11 21-23" fill="none" stroke="#FFFFFF" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>
'''


salvar("logo-icone.svg", svg(512, 512, icone(), "Agenda Pessoal"))
salvar("favicon.svg", svg(512, 512, icone("f"), "Agenda"))
salvar("icone-quadrado.svg", svg(512, 512, icone("q", raio=0), "Agenda"))


# --------------------------------------------------------------- Logotipo
def logo(cor_nome, cor_sub, sufixo):
    alt = 120
    t1, w1 = texto("Agenda", "ExtraBold", 66, 142, 74, cor_nome, tracking=-1)
    t2, w2 = texto("PESSOAL", "SemiBold", 16.5, 145, 103, cor_sub, tracking=6)
    largura = int(142 + max(w1, w2) + 6)
    corpo = f'<g transform="scale({alt / 512})">{icone("l" + sufixo)}</g>{t1}{t2}'
    return svg(largura, alt, corpo, "Agenda Pessoal")


salvar("logo.svg", logo(ROXO_ESC, ROXO_CLA, "c"))
salvar("logo-branco.svg", logo("#FFFFFF", "#D9C7EA", "b"))


# ----------------------------------------------------- Ilustração do login
def ilustracao_login():
    # Grade 7x5 com padrão de 6x1 rotativo
    L, F, FE, AT = LILAS_CLA, VERMELHO, VERDE, AMARELO
    mapa = [
        [L, L, F, L, L, L, L],
        [L, F, L, L, FE, FE, FE],
        [F, L, L, L, FE, FE, L],
        [L, L, AT, F, L, L, L],
        [L, L, L, L, L, F, L],
    ]
    cel = []
    for r, linha in enumerate(mapa):
        for c, cor in enumerate(linha):
            x, y = 157 + c * 48, 182 + r * 48
            cel.append(f'<rect x="{x}" y="{y}" width="38" height="38" rx="10" fill="{cor}"/>')
    hoje_x, hoje_y = 157 + 3 * 48, 182 + 2 * 48
    cel.append(f'<rect x="{hoje_x - 4}" y="{hoje_y - 4}" width="46" height="46" rx="13" fill="none" '
               f'stroke="{ROXO_MED}" stroke-width="3"/>')
    dias = "SEG TER QUA QUI SEX SÁB DOM".split()
    cab = "".join(texto(d, "Bold", 10, 176 + i * 48, 172, ROXO_CLA, tracking=0.5, ancora="middle")[0]
                  for i, d in enumerate(dias))
    mes, _ = texto("DEZEMBRO", "ExtraBold", 18, 157, 140, "#FFFFFF", tracking=2.5)
    validado, wv = texto("Tudo em dia", "Bold", 15, 0, 0, "#FFFFFF")
    pontos = "".join(f'<circle cx="{40 + (i % 6) * 18}" cy="{60 + (i // 6) * 18}" r="3" fill="{LILAS}" opacity=".55"/>'
                     for i in range(30))
    pontos2 = "".join(f'<circle cx="{520 + (i % 5) * 18}" cy="{420 + (i // 5) * 18}" r="3" fill="{LILAS}" opacity=".55"/>'
                      for i in range(20))

    def estrela(x, y, s, cor):
        return (f'<path transform="translate({x} {y}) scale({s})" fill="{cor}" '
                f'd="M0-10C1-3 3-1 10 0 3 1 1 3 0 10-1 3-3 1-10 0-3-1-1-3 0-10z"/>')

    def avatar(cx, cy, fundo, corpo):
        return f'''<g>
  <circle cx="{cx}" cy="{cy}" r="38" fill="#FFFFFF"/>
  <circle cx="{cx}" cy="{cy}" r="32" fill="{fundo}"/>
  <clipPath id="av{cx}"><circle cx="{cx}" cy="{cy}" r="32"/></clipPath>
  <g clip-path="url(#av{cx})">
    <circle cx="{cx}" cy="{cy - 6}" r="11" fill="#FFFFFF" opacity=".95"/>
    <path d="M{cx - 22} {cy + 32}a22 20 0 0 1 44 0z" fill="{corpo}"/>
  </g></g>'''

    return svg(640, 540, f'''
<defs>
  <linearGradient id="lgcab" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{ROXO}"/><stop offset="1" stop-color="{ROXO_CLA}"/>
  </linearGradient>
  <filter id="lgsombra" x="-20%" y="-20%" width="140%" height="150%">
    <feGaussianBlur stdDeviation="14"/>
  </filter>
</defs>
<path fill="{LILAS_FUNDO}" d="M98 168C120 70 238 28 352 44c118 17 222 74 236 182 14 106-50 210-170 250-122 40-262 22-322-62-46-64-16-150 2-246z"/>
{pontos}{pontos2}
<rect x="135" y="122" width="370" height="340" rx="28" fill="{ROXO_ESC}" opacity=".18" filter="url(#lgsombra)"/>
<rect x="135" y="100" width="370" height="340" rx="28" fill="#FFFFFF"/>
<path d="M163 100h314a28 28 0 0 1 28 28v28H135v-28a28 28 0 0 1 28-28z" fill="url(#lgcab)"/>
{mes}
<circle cx="452" cy="134" r="5" fill="#FFFFFF" opacity=".55"/><circle cx="470" cy="134" r="5" fill="#FFFFFF" opacity=".8"/>
{cab}{''.join(cel)}
<g transform="translate(500 112)">
  <circle r="58" fill="#FFFFFF"/>
  <circle r="48" fill="none" stroke="{ROXO_MED}" stroke-width="8"/>
  <path d="M0 -26V0l18 12" fill="none" stroke="{ROXO_ESC}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
  <circle r="5" fill="{VERMELHO}"/>
</g>
{avatar(150, 438, ROXO_CLA, LILAS_CLA)}
{avatar(214, 462, AZUL, "#CFE2FF")}
<g transform="translate({500 - (wv + 54)} 438)">
  <rect width="{wv + 54}" height="40" rx="20" fill="{VERDE}"/>
  <circle cx="20" cy="20" r="11" fill="#FFFFFF" opacity=".25"/>
  <path d="M14 20l4 4 8-9" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
  <g transform="translate(38 25.5)">{validado}</g>
</g>
{estrela(84, 300, 1.6, LILAS)}{estrela(580, 250, 1.1, ROXO_CLA)}{estrela(560, 70, .8, AMARELO)}
''', "Calendário com as tarefas em dia")


salvar("login-ilustracao.svg", ilustracao_login())


# ----------------------------------------------------------- Telas vazias
def base_vazio(conteudo, titulo):
    return svg(240, 180, f'''
<circle cx="120" cy="92" r="72" fill="{LILAS_FUNDO}"/>
<circle cx="38" cy="40" r="4" fill="{LILAS}" opacity=".6"/><circle cx="206" cy="58" r="6" fill="{LILAS}" opacity=".45"/>
<circle cx="200" cy="150" r="3.5" fill="{ROXO_CLA}" opacity=".5"/>
{conteudo}''', titulo)


def badge(cx, cy, cor, simbolo):
    simbolos = {
        "mais": f'<path d="M{cx} {cy - 9}v18M{cx - 9} {cy}h18" stroke="#FFF" stroke-width="4" stroke-linecap="round"/>',
        "check": f'<path d="M{cx - 9} {cy}l6 6 12-13" fill="none" stroke="#FFF" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>',
        "magia": f'<path d="M{cx - 8} {cy + 8}l13-13" stroke="#FFF" stroke-width="4" stroke-linecap="round"/>'
                 f'<path transform="translate({cx + 6} {cy - 7}) scale(.55)" fill="#FFF" d="M0-10C1-3 3-1 10 0 3 1 1 3 0 10-1 3-3 1-10 0-3-1-1-3 0-10z"/>',
    }
    return (f'<circle cx="{cx}" cy="{cy}" r="21" fill="#FFF"/><circle cx="{cx}" cy="{cy}" r="17" fill="{cor}"/>'
            + simbolos[simbolo])


def pessoa(cx, cy, s=1, tracejado=True):
    estilo = (f'fill="#FFF" stroke="{LILAS}" stroke-width="3" stroke-dasharray="6 5"' if tracejado
              else f'fill="{LILAS_CLA}"')
    return (f'<g transform="translate({cx} {cy}) scale({s})">'
            f'<circle cy="-22" r="16" {estilo}/><path d="M-30 30a30 30 0 0 1 60 0z" {estilo}/></g>')


salvar("vazio-membros.svg", base_vazio(
    pessoa(92, 100, .85) + pessoa(140, 92) + badge(172, 128, ROXO_MED, "mais"), "Nenhum membro"))


def caixa(x, y, feita=False):
    """Caixinha de checklist (feita = preenchida com ✓)."""
    if feita:
        return (f'<rect x="{x}" y="{y}" width="14" height="14" rx="4" fill="{VERDE}"/>'
                f'<path d="M{x + 3.5} {y + 7.5}l2.5 2.5 5-5.5" fill="none" stroke="#FFF" stroke-width="2.2" '
                f'stroke-linecap="round" stroke-linejoin="round"/>')
    return (f'<rect x="{x}" y="{y}" width="14" height="14" rx="4" fill="#FFF" stroke="{LILAS}" '
            f'stroke-width="2" stroke-dasharray="3 2.5"/>')


salvar("vazio-tarefas.svg", base_vazio(f'''
<rect x="74" y="36" width="92" height="112" rx="12" fill="#FFF" stroke="{LILAS_CLA}" stroke-width="3"/>
<rect x="100" y="28" width="40" height="18" rx="6" fill="{ROXO_MED}"/>
{caixa(88, 62)}<rect x="110" y="65" width="42" height="7" rx="3.5" fill="{LILAS_CLA}"/>
{caixa(88, 88)}<rect x="110" y="91" width="34" height="7" rx="3.5" fill="{LILAS_CLA}"/>
{caixa(88, 114)}<rect x="110" y="117" width="38" height="7" rx="3.5" fill="{LILAS_CLA}"/>
{badge(164, 136, ROXO_MED, "mais")}''', "Nenhuma tarefa"))

salvar("vazio-financas.svg", base_vazio(f'''
<rect x="66" y="58" width="106" height="74" rx="14" fill="#FFF" stroke="{LILAS_CLA}" stroke-width="3"/>
<path d="M66 76h106" stroke="{LILAS_CLA}" stroke-width="3"/>
<rect x="138" y="88" width="34" height="26" rx="8" fill="{ROXO_MED}"/>
<circle cx="151" cy="101" r="4.5" fill="#FFF"/>
<circle cx="96" cy="48" r="15" fill="{AMARELO}"/><circle cx="96" cy="48" r="10" fill="none" stroke="#FFF" stroke-width="2.5" opacity=".7"/>
<rect x="80" y="96" width="36" height="7" rx="3.5" fill="{LILAS_CLA}"/>
<rect x="80" y="110" width="24" height="7" rx="3.5" fill="{LILAS_CLA}"/>
{badge(170, 136, ROXO_MED, "mais")}''', "Nenhum lançamento"))

salvar("vazio-relatorios.svg", base_vazio(f'''
<path d="M70 140h100" stroke="{LILAS}" stroke-width="3" stroke-linecap="round"/>
<rect x="78" y="96" width="18" height="40" rx="5" fill="#FFF" stroke="{LILAS}" stroke-width="2.5" stroke-dasharray="5 4"/>
<rect x="106" y="70" width="18" height="66" rx="5" fill="#FFF" stroke="{LILAS}" stroke-width="2.5" stroke-dasharray="5 4"/>
<rect x="134" y="84" width="18" height="52" rx="5" fill="#FFF" stroke="{LILAS}" stroke-width="2.5" stroke-dasharray="5 4"/>
<path d="M80 80l28-22 26 12 26-24" fill="none" stroke="{ROXO_MED}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
{badge(170, 132, ROXO_CLA, "magia")}''', "Sem dados no período"))

salvar("vazio-tudo-certo.svg", base_vazio(f'''
<rect x="78" y="40" width="84" height="104" rx="12" fill="#FFF" stroke="{LILAS_CLA}" stroke-width="3"/>
<rect x="100" y="32" width="40" height="18" rx="6" fill="{ROXO_MED}"/>
<rect x="94" y="68" width="52" height="7" rx="3.5" fill="{LILAS_CLA}"/>
<rect x="94" y="86" width="40" height="7" rx="3.5" fill="{LILAS_CLA}"/>
<rect x="94" y="104" width="46" height="7" rx="3.5" fill="{LILAS_CLA}"/>
{badge(158, 132, VERDE, "check")}''', "Nenhum problema encontrado"))


def mini_calendario(cx, cy, conteudo_celulas=True, w=96, h=88):
    x, y = cx - w / 2, cy - h / 2
    cel = ""
    if conteudo_celulas:
        for r in range(3):
            for c in range(4):
                cel += (f'<rect x="{x + 12 + c * 19}" y="{y + 30 + r * 18}" width="13" height="12" rx="3" '
                        f'fill="none" stroke="{LILAS}" stroke-width="2" stroke-dasharray="3 2.5"/>')
    return f'''<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#FFF" stroke="{LILAS_CLA}" stroke-width="3"/>
<path d="M{x + 12} {y}h{w - 24}a12 12 0 0 1 12 12v8H{x}v-8a12 12 0 0 1 12-12z" fill="{ROXO_MED}"/>
<rect x="{x + 24}" y="{y - 8}" width="8" height="16" rx="4" fill="{ROXO_CLA}"/>
<rect x="{x + w - 32}" y="{y - 8}" width="8" height="16" rx="4" fill="{ROXO_CLA}"/>{cel}'''


salvar("vazio-agenda.svg", base_vazio(mini_calendario(118, 96) + badge(166, 134, ROXO_MED, "mais"),
                                      "Nada agendado"))

interrogacao, _ = texto("?", "ExtraBold", 54, 118, 128, ROXO_MED, ancora="middle")
salvar("erro-404.svg", base_vazio(mini_calendario(118, 96, False) + interrogacao, "Página não encontrada"))

salvar("erro-403.svg", base_vazio(mini_calendario(118, 96, False) + f'''
<path d="M106 96v-8a12 12 0 0 1 24 0v8" fill="none" stroke="{ROXO_MED}" stroke-width="6" stroke-linecap="round"/>
<rect x="98" y="94" width="40" height="32" rx="7" fill="{ROXO_MED}"/>
<circle cx="118" cy="107" r="4.5" fill="#FFF"/><rect x="116" y="108" width="4" height="9" rx="2" fill="#FFF"/>''',
                                      "Acesso negado"))

# ------------------------------------------------------ Padrão de fundo
salvar("padrao-grade.svg", svg(48, 48, f'<rect x="6" y="6" width="14" height="14" rx="4" fill="{ROXO_MED}" opacity=".06"/>'
                                       f'<rect x="28" y="28" width="14" height="14" rx="4" fill="{ROXO_MED}" opacity=".04"/>',
                               ""))


# ------------------------------------------- Imagem de compartilhamento
def og():
    cel = ""
    paleta = [LILAS, LILAS, VERMELHO, LILAS, VERDE, LILAS, AMARELO, LILAS, LILAS, AZUL]
    for r in range(7):
        for c in range(7):
            cor = paleta[(r * 3 + c * 7) % len(paleta)]
            op = .9 if cor != LILAS else .22
            cel += f'<rect x="{c * 64}" y="{r * 64}" width="50" height="50" rx="13" fill="{cor}" opacity="{op}"/>'
    nome, _ = texto("Agenda", "ExtraBold", 112, 90, 372, "#FFFFFF", tracking=-2)
    sub, _ = texto("PESSOAL", "SemiBold", 26, 96, 418, "#D9C7EA", tracking=9)
    l1, _ = texto("Tarefas do dia a dia e finanças da casa", "Medium", 30, 92, 486, "#FFFFFF")
    l2, _ = texto("em um só lugar, sem esquecer nada.", "Medium", 30, 92, 526, "#FFFFFF")
    chips = ""
    x = 92
    for fmt in ("DIÁRIAS", "SEMANAIS", "PONTUAIS", "FINANÇAS"):
        t, w = texto(fmt, "Bold", 18, 0, 0, "#FFFFFF", tracking=1.5)
        chips += (f'<g transform="translate({x} 560)"><rect width="{w + 32}" height="40" rx="20" fill="#FFFFFF" '
                  f'fill-opacity=".14" stroke="#FFFFFF" stroke-opacity=".35"/><g transform="translate(16 27)">{t}</g></g>')
        x += w + 44
    return svg(1200, 630, f'''
<defs><linearGradient id="ogbg" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#2F1745"/><stop offset=".6" stop-color="{ROXO}"/><stop offset="1" stop-color="{ROXO_CLA}"/>
</linearGradient></defs>
<rect width="1200" height="630" fill="url(#ogbg)"/>
<g transform="translate(735 70) rotate(-8 224 224)">{cel}</g>
<g transform="translate(90 96) scale(.3125)">{icone("og")}</g>
{nome}{sub}{l1}{l2}{chips}''', "Agenda Pessoal")


salvar("og-image.svg", og())

# Arquivos do kit antigo (Escala de Trabalho) que não fazem sentido aqui
for obsoleto in ("vazio-colaboradores.svg", "vazio-setores.svg", "vazio-escala.svg"):
    (SAIDA / obsoleto).unlink(missing_ok=True)


# ------------------------------------------------------------- Rasterização
def rasterizar(origem, largura, altura):
    """SVG -> PNG (bytes). Usa rsvg-convert se instalado; senão, cairosvg."""
    if shutil.which("rsvg-convert"):
        return subprocess.run(["rsvg-convert", "-w", str(largura), "-h", str(altura), str(SAIDA / origem)],
                              check=True, capture_output=True).stdout
    import cairosvg
    return cairosvg.svg2png(url=str(SAIDA / origem), output_width=largura, output_height=altura)


def png(origem, largura, altura):
    return Image.open(io.BytesIO(rasterizar(origem, largura, altura))).convert("RGBA")


# .ico com 16, 32 e 48 px, cada tamanho rasterizado do SVG (nítido em cada escala)
png("favicon.svg", 48, 48).save(SAIDA / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48)],
                                append_images=[png("favicon.svg", 16, 16), png("favicon.svg", 32, 32)])
for nome, origem, t in (("apple-touch-icon.png", "icone-quadrado.svg", 180),
                        ("icone-192.png", "logo-icone.svg", 192),
                        ("icone-512.png", "logo-icone.svg", 512)):
    imagem = png(origem, t, t)
    if nome == "apple-touch-icon.png":   # iOS: quadrado e sem transparência
        fundo = Image.new("RGB", imagem.size, "#FFFFFF")
        fundo.paste(imagem, mask=imagem)
        imagem = fundo
    imagem.save(SAIDA / nome, optimize=True)
png("og-image.svg", 1200, 630).convert("RGB").save(SAIDA / "og-image.png", optimize=True)

(SAIDA / "site.webmanifest").write_text(json.dumps({
    "name": "Agenda Pessoal",
    "short_name": "Agenda",
    "icons": [
        {"src": "/static/img/icone-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "/static/img/icone-512.png", "sizes": "512x512", "type": "image/png"},
    ],
    "theme_color": ROXO,
    "background_color": "#F5F3F8",
    "display": "standalone",
    "start_url": "/",
}, ensure_ascii=False, indent=2), encoding="utf-8")

print(sorted(p.name for p in SAIDA.iterdir()))
