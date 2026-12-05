# Agenda Pessoal
## Agendamento de tarefas do cotidiano e controle financeiro

> A intenção é, além de controlar as finanças domésticas, auxiliar no controle das tarefas diárias, semanais e tarefas pontuais, com uso de banco de dados e interfaces web com Python/Flask ("nosso framework de cada dia"). Este projeto é pensado para auxiliar, qualquer um, mas principalmente, pessoas com TDAH ou qualquer outro transtorno ou limitação de memória:

### Vamos:

1. vamos criar um fork do nosso projeto https://github.com/inaciowagner/economia-domestica-inteligente.git
2. neste novo fork, além do controle financeiro, vamos controlar as terefas cotidianas;
3. a intenção é um software para auxiliar com agendamento de tarefas em 3 cenários:
    a) tarefas diárias;
    b) tarefas semanais;
    c) tarefas pontuais.

## Identidade visual

Paleta da marca: `#2E1A40` (roxo escuro), `#4B2A63` (theme-color), `#5B2E86` (primária), `#6E4A8A`, `#B48CD9` (lilás), `#E4D8F1`, `#F1EAF8`. No CSS (`app/static/css/estilo.css`) elas são as variáveis `--roxo-escuro`, `--primaria-escura`, `--primaria`, `--roxo-claro`, `--destaque`, `--lilas-claro` e `--lilas-fundo`. Verde, vermelho e laranja continuam semânticos (entrada/feito, saída/atraso, atenção).

Arquivos em `app/static/img/`:

| Arquivo | Uso |
|---|---|
| `logo.svg` / `logo-branco.svg` | Logo horizontal 398×120 (fundo claro / navbar roxa) |
| `logo-icone.svg`, `icone-quadrado.svg` | Só o ícone (cantos arredondados / quadrado) |
| `favicon.svg`, `favicon.ico` | Favicon (o .ico tem 16, 32 e 48 px) |
| `apple-touch-icon.png` | 180 px, sem transparência |
| `icone-192.png`, `icone-512.png`, `site.webmanifest` | PWA / atalho na tela inicial |
| `og-image.png` (+ `.svg`) | Prévia de link 1200×630 |
| `login-ilustracao.svg` | Painel ilustrado do login (640×540) |
| `padrao-grade.svg` | Textura de fundo (tile 48×48) |
| `vazio-tarefas.svg`, `vazio-agenda.svg`, `vazio-financas.svg`, `vazio-relatorios.svg`, `vazio-membros.svg`, `vazio-tudo-certo.svg` | Estados vazios (240×180), via macro `estado_vazio` em `_macros.html` |
| `erro-404.svg`, `erro-403.svg` | Páginas de erro (240×180) |

**Regra:** os assets são gerados por `tools/gerar_artes.py`. Para mudar uma arte, edite o script e regere (`python tools/gerar_artes.py`); não edite SVG à mão. O script depende de `fonttools`, `Pillow`, da fonte Inter em OTF (`sudo apt install fonts-inter` ou em `~/.local/share/fonts/inter`) e de `rsvg-convert` (`sudo apt install librsvg2-bin`) ou, na falta dele, do pacote `cairosvg`. As dependências de desenvolvimento estão em `requirements-dev.txt`.

Regras de uso: logos com `alt` descritivo; ilustrações decorativas com `alt=""`; `width` e `height` em toda `<img>`; `loading="lazy"` no que fica abaixo da primeira dobra; SVGs sempre via `<img>`, nunca inline.



