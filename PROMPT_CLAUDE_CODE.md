# Prompt: integrar o kit visual ao projeto Escala de Trabalho

Cole o texto abaixo no Claude Code, na raiz do projeto, depois de extrair `kit-visual-escala.zip` nessa mesma raiz.

---

Leia o CLAUDE.md antes de começar. Acabei de extrair um kit visual na raiz do projeto. Os arquivos estão em `app/static/img/` e o gerador em `tools/gerar_artes.py`. Integre o kit às telas seguindo as instruções abaixo. Apresente o plano antes de editar.

## Arquivos do kit (`app/static/img/`)

| Arquivo | Uso |
|---|---|
| `logo.svg` | Logo horizontal para fundo claro (356×120) |
| `logo-branco.svg` | Logo horizontal para fundo roxo (navbar) |
| `logo-icone.svg` | Só o ícone, cantos arredondados |
| `favicon.svg`, `favicon.ico` | Favicon (o .ico tem 16, 32 e 48 px) |
| `apple-touch-icon.png` | 180 px, quadrado, sem transparência |
| `icone-192.png`, `icone-512.png`, `site.webmanifest` | PWA / atalho na tela inicial |
| `og-image.png` | Prévia de link no WhatsApp e redes (1200×630) |
| `login-ilustracao.svg` | Painel ilustrado da tela de login (640×540) |
| `padrao-grade.svg` | Textura sutil de fundo (tile 48×48) |
| `vazio-colaboradores.svg`, `vazio-setores.svg`, `vazio-escala.svg`, `vazio-tudo-certo.svg` | Telas vazias (240×180) |
| `erro-404.svg`, `erro-403.svg` | Páginas de erro (240×180) |

Paleta da marca: `#2E1A40` (roxo escuro), `#4B2A63`, `#5B2E86` (primária), `#6E4A8A`, `#B48CD9` (lilás), `#E4D8F1`, `#F1EAF8`. **Não altere o dict `TIPOS` em `services/grade.py`.** As cores dos tipos de dia continuam vindo só de lá.

## Tarefas

1. **`base.html` (`<head>`):**
   - favicon SVG com fallback `.ico`, `apple-touch-icon` e `manifest`;
   - meta `description`;
   - Open Graph (`og:title`, `og:description`, `og:image` com URL absoluta via `url_for('static', filename='img/og-image.png', _external=True)`, `og:type`) e `twitter:card=summary_large_image`.
   - Mantenha o `theme-color` em `#4B2A63`.

2. **Navbar:** troque o ícone e o texto "Escala" do `navbar-brand` por `<img src="logo-branco.svg" alt="Escala de Trabalho" height="36">`, com `width` proporcional para não haver layout shift. No offcanvas mobile, o logo também aparece no cabeçalho.

3. **Login (`auth/login.html`):**
   - Layout dividido a partir de `lg`. À esquerda, um painel (`d-none d-lg-flex`) com fundo `#F1EAF8`, a textura `padrao-grade.svg`, a `login-ilustracao.svg` centralizada e uma frase curta ("Escalas organizadas, validadas pela CLT e prontas para exportar"). À direita, o formulário atual com `logo.svg` (altura ~56px) no lugar do ícone.
   - Abaixo de `lg`, só o formulário, centralizado, com o logo.
   - A página deve ocupar 100vh sem rolagem em telas comuns.

4. **Macro de estado vazio em `_macros.html`:** `estado_vazio(imagem, titulo, texto=none, url_acao=none, texto_acao=none, icone_acao=none)`. Ela renderiza a imagem (`max-width: 220px; width: 60%`, `alt=""` porque é decorativa), o título `h2.h5`, o texto `text-body-secondary` e um botão opcional, tudo centralizado e com padding vertical generoso. Adicione o CSS `.estado-vazio` em `app.css`.

5. **Use a macro em:**
   - `main/inicio.html`: sem setores → `vazio-setores.svg` + botão "Cadastrar setor" (só para admin).
   - `admin/colaboradores.html` e `admin/setores.html`: lista vazia → imagem correspondente + botão de cadastro (no lugar da linha "Nenhum ... cadastrado").
   - `escalas/grade.html`: setor sem colaboradores → `vazio-colaboradores.svg`. Setor com colaboradores mas nenhum dia preenchido no mês → `vazio-escala.svg` + botão "Gerar escala" (`escalas.gerar`) acima da grade. Para isso, adicione a propriedade `Grade.vazia` em `services/grade.py`, com teste em `tests/`.
   - Painel de validação da grade: quando não houver alertas, mostre `vazio-tudo-certo.svg` pequeno (~120px) com "Nenhum problema encontrado". O `grade.js` recria essa lista ao salvar uma célula, então atualize também o trecho que monta o estado "sem alertas".
   - `main/minha_escala.html`: usuário sem colaborador vinculado → `vazio-colaboradores.svg` com a mensagem atual.
   - `erro.html`: `erro-404.svg` ou `erro-403.svg` conforme o código (use a 404 como padrão para outros códigos).

6. **Página de login e de erro sem navbar:** confira se o layout fica bom quando `current_user` não está autenticado.

7. **Acessibilidade e performance:**
   - Logos com `alt` descritivo. Ilustrações decorativas com `alt=""`.
   - `width` e `height` em todas as `<img>`. `loading="lazy"` nas que não aparecem no primeiro scroll.
   - Não inline os SVGs no HTML. Use `<img>`, para o navegador fazer cache.

8. **CLAUDE.md:** adicione a seção "Identidade visual", com a paleta, a lista de arquivos e a regra de que os assets são gerados por `tools/gerar_artes.py`. Para regerar, o script depende de `fonttools`, da fonte Inter instalada e do `rsvg-convert` (`sudo apt install librsvg2-bin fonts-inter imagemagick`). Edite o script e regere em vez de editar SVG à mão. Adicione `fonttools` em `requirements-dev.txt`.

9. **Verificação:** suba o app e confira login, painel, grade (vazia e preenchida), cadastros vazios, minha escala e as páginas 403/404 nas larguras 360px, 768px e 1280px. Rode `pytest -q`. No fim, liste o que mudou por arquivo.

Restrições: não adicione dependências de runtime, não use frameworks JS e não mude regras de negócio. Faça um commit separado para o kit ("Adiciona identidade visual") e outro para a integração nas telas.
