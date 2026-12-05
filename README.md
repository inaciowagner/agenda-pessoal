# Agenda Pessoal

Tarefas do dia a dia e finanças da casa em um só lugar. Pensado para qualquer pessoa, e principalmente para quem tem TDAH ou outra dificuldade de memória: poucas coisas por vez, lembretes visíveis e nada de pilha de pendências.

Fork da [Economia Doméstica Inteligente](https://github.com/inaciowagner/economia-domestica-inteligente), em Python/Flask e PostgreSQL.

## O que faz

**Agenda de tarefas**
- Tarefas **diárias** (remédio, refeições), **semanais** em dias escolhidos (lixo, feira) e **pontuais** (consulta, entrega).
- Tela **Hoje**: progresso do dia, captura rápida ("anote antes de esquecer"), botão grande de "feito", adiar para amanhã, pular, contas que vencem hoje e tarefas que ficaram para trás.
- Tela **Semana**: os 7 dias lado a lado.
- Responsável por tarefa, prioridade, horário, categorias e passo a passo.

**Finanças**
- Receitas, despesas, contas a pagar (com parcelas e recorrência) e a receber.
- Metas de gasto por categoria e alertas de vencimento.

**Dashboard e relatórios**
- Dashboard com tarefas (hoje, atrasadas, taxa da semana, sequência de dias completos, gráfico de 14 dias) e finanças.
- Relatórios de taxa de conclusão por repetição, categoria e responsável, tarefas mais adiadas, orçamento × realizado, fluxo de caixa e balanço anual.
- Exportação em CSV e PDF.

Multiusuário por família: cada família vê só os próprios dados.

## Como rodar

```bash
python -m venv venv
venv/bin/pip install -r requirements-dev.txt
docker compose up -d                 # PostgreSQL na porta 5433
cp .env.example .env                 # gere uma SECRET_KEY (instruções no arquivo)
venv/bin/python criarDB.py --demo    # dados de demonstração (apaga o que houver)
venv/bin/python main.py              # http://127.0.0.1:5000
```

Login da demo: `demo@familia.com` / `demo12345` (ou `bruno@familia.com`, membro).

Para um banco vazio, use `venv/bin/python criarDB.py` e crie a conta em **Cadastre sua família**.

## Testes

```bash
venv/bin/python -m pytest -q
```

Os testes usam um SQLite temporário e não tocam no banco de desenvolvimento.

## Identidade visual

Os logos, ícones e ilustrações em `app/static/img/` são gerados por `tools/gerar_artes.py`. Veja a seção "Identidade visual" do `CLAUDE.md`.

## Licença

MIT. Veja `LICENSE`.
