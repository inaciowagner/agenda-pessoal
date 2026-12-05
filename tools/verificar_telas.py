"""
Verificação visual das telas: screenshots em 360, 768 e 1280 px e checagem
automática de overflow horizontal, <img> sem width/height, imagens quebradas,
erros de JavaScript e login sem rolagem vertical.

Uso (com o app rodando e o banco demo criado por `python criarDB.py --demo`):
    flask --app main run --port 5050
    python tools/verificar_telas.py [URL_BASE] [PASTA_SAIDA]

Usa o Google Chrome instalado (Playwright com channel="chrome"); depende de
`playwright`, listado em requirements-dev.txt.
"""
import os
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5050"
SAIDA = sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix="agenda-telas-")
LARGURAS = [360, 768, 1280]
ALTURAS = {360: 760, 768: 1024, 1280: 800}

PAGINAS_DEMO = ["/", "/hoje", "/semana", "/tarefas", "/tarefas/nova?tipo=semanal", "/receitas",
                "/contas-pagar", "/contas-pagar?status=Cancelado", "/relatorios", "/configuracoes/categorias",
                "/nao-existe"]
PAGINAS_VAZIA = ["/", "/hoje", "/semana", "/tarefas", "/despesas", "/relatorios?conteudo=tarefas"]


def nome(url):
    return url.strip("/").replace("/", "_").replace("?", "_").replace("=", "-").replace("&", "_") or "dashboard"


def checar(page, rotulo, problemas):
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, w: window.innerWidth,"
                      " sh: document.documentElement.scrollHeight, h: window.innerHeight,"
                      " imgs: [...document.images].filter(i => !i.getAttribute('width') || !i.getAttribute('height')).length,"
                      " quebradas: [...document.images].filter(i => i.complete && i.naturalWidth === 0).map(i => i.src)})")
    if m["sw"] > m["w"] + 1:
        problemas.append(f"{rotulo}: overflow horizontal ({m['sw']} > {m['w']})")
    if m["imgs"]:
        problemas.append(f"{rotulo}: {m['imgs']} <img> sem width/height")
    if m["quebradas"]:
        problemas.append(f"{rotulo}: imagens quebradas {m['quebradas']}")
    return m


def main():
    problemas = []
    os.makedirs(SAIDA, exist_ok=True)
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome", headless=True)
        for largura in LARGURAS:
            ctx = nav.new_context(viewport={"width": largura, "height": ALTURAS[largura]}, locale="pt-BR")
            page = ctx.new_page()
            erros_js = []
            page.on("pageerror", lambda e: erros_js.append(str(e)))
            for url in ["/login", "/criarconta", "/nao-existe"]:
                page.goto(BASE + url)
                m = checar(page, f"{largura} {url} (deslogado)", problemas)
                if url == "/login" and largura >= 768 and m["sh"] > m["h"] + 1:
                    problemas.append(f"{largura} /login: rolagem vertical ({m['sh']} > {m['h']})")
                page.screenshot(path=f"{SAIDA}/{largura}_deslogado_{nome(url)}.png", full_page=True)
            page.goto(BASE + "/login")
            page.fill("input[name=email]", "demo@familia.com")
            page.fill("input[name=senha]", "demo12345")
            page.click("input[type=submit]")
            page.wait_for_url(BASE + "/")
            for url in PAGINAS_DEMO:
                page.goto(BASE + url)
                page.wait_for_timeout(350)   # gráficos (Chart.js) terminam de animar
                checar(page, f"{largura} {url}", problemas)
                page.screenshot(path=f"{SAIDA}/{largura}_demo_{nome(url)}.png", full_page=True)
            if largura < 1200:   # menu hambúrguer aberto
                page.goto(BASE + "/hoje")
                page.click("label.cabecalho-toggle-botao")
                page.screenshot(path=f"{SAIDA}/{largura}_demo_menu.png")
            ctx.close()
            if erros_js:
                problemas.append(f"{largura}: erros JS {erros_js}")

        # família nova, sem dados: estados vazios
        ctx = nav.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        page.goto(BASE + "/criarconta")
        page.fill("input[name=nome_familia]", "Família Vazia")
        page.fill("input[name=nome]", "Teste Vazio")
        page.fill("input[name=email]", f"vazio{int(time.time())}@teste.com")
        page.fill("input[name=senha]", "senha12345")
        page.fill("input[name=confirm_senha]", "senha12345")
        page.click("input[type=submit]")
        page.wait_for_url(BASE + "/")
        for url in PAGINAS_VAZIA:
            page.goto(BASE + url)
            checar(page, f"vazia {url}", problemas)
            page.screenshot(path=f"{SAIDA}/1280_vazia_{nome(url)}.png", full_page=True)
        ctx.close()
        nav.close()
    print(f"Screenshots em {SAIDA}")
    print("\n".join(problemas) if problemas else "Nenhum problema encontrado")
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
