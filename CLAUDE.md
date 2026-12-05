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

## Como rodar

```bash
docker compose up -d                      # PostgreSQL na porta 5433
cp .env.example .env                      # e gere uma SECRET_KEY
venv/bin/pip install -r requirements-dev.txt
venv/bin/python criarDB.py --demo         # APAGA tudo e cria a família demo (demo@familia.com / demo12345)
venv/bin/python main.py                   # http://127.0.0.1:5000
venv/bin/python -m pytest -q              # testes (SQLite temporário, não toca no Postgres)
venv/bin/python tools/verificar_telas.py  # screenshots 360/768/1280 + checagem de layout (app rodando na 5050)
```

Sem Alembic: `python criarDB.py` (sem `--demo`) cria as tabelas novas, mantém as existentes e aplica a lista `MIGRACOES` (comandos `ALTER TABLE ... IF NOT EXISTS`, seguros de repetir). **Ao adicionar uma coluna em tabela que já existe, inclua o comando em `MIGRACOES`** e rode `python criarDB.py` em cada instância (demo e `minha_agenda_pessoal`).

## Arquitetura

- `app/__init__.py`: Flask, extensões, filtros Jinja (`moeda`, `data`, `data_extenso`, `hora`).
- `app/models.py`: finanças (`Familia`, `Usuario`, `Categoria`, `Receita`, `Despesa`, `ContaPagar`, `ContaReceber`) e agenda (`Tarefa`, `Ocorrencia`). **Rótulos, ícones e cores de tipos de tarefa, status e prioridades vêm só dos dicts `TIPOS_TAREFA`, `STATUS_OCORRENCIA` e `PRIORIDADES`.**
- `app/agenda.py`: regras da agenda. `ocorre_em`/`datas_no_periodo` são puras; ocorrências são geradas sob demanda (`gerar_ocorrencias`), sem job em segundo plano.
- `app/routes.py`: autenticação, dashboard, finanças, relatórios, configurações. `app/routes_agenda.py`: Hoje, Semana, Tarefas e ações nas ocorrências.
- `app/utils.py`: períodos, somatórios, exportação CSV/PDF.
- Categorias de tarefa usam a mesma tabela `Categoria` com `tipo="tarefa"`.
- Compra parcelada no cartão (`CARTAO_PARCELADO` em `forms.py`): cada parcela é uma `Despesa` no seu mês, ligadas por `parcelamento_id`; `calcular_parcelas` (utils) faz a última parcela absorver os centavos. Editar altera uma parcela; `/despesas/parcelamento/<id>/excluir` remove a compra inteira.

Regras da agenda (pensadas para TDAH):
- Tarefa = regra (diária, semanal com dias marcados, pontual). Ocorrência = a tarefa num dia, com status `pendente`, `feita`, `adiada` ou `pulada`.
- Só tarefas **pontuais** acumulam atraso ("Ficaram para trás"). Recorrentes perdidas contam como não feitas no relatório, mas não viram pilha de pendências.
- "Adiar" empurra para amanhã; numa recorrente que já acontece amanhã, vira "pulada". Adiadas não entram na taxa de conclusão; puladas não quebram a sequência de dias.
- Editar uma tarefa remove só as ocorrências futuras pendentes que deixaram de valer; o histórico fica.

Convenções herdadas: tudo filtrado por `familia_id` (use `obter_da_familia` para buscar por id), alterações sempre via POST com CSRF, valores em `Numeric(12, 2)`, sem frameworks JS (só Chart.js via CDN nos gráficos).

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



