"""
criarDB.py — cria as tabelas no PostgreSQL e (opcionalmente) popula dados de demonstração.

Uso (com o ambiente virtual ativo e o .env configurado):
    python criarDB.py           -> cria as tabelas que ainda não existem e aplica as migrações
                                   (colunas novas em tabelas antigas; seguro rodar várias vezes)
    python criarDB.py --demo    -> APAGA TUDO e recria com uma família de demonstração
                                   (finanças + tarefas com 4 semanas de histórico)
                                   login: demo@familia.com   senha: demo12345
"""

import random
import sys
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal

from app import app, bcrypt, data_hoje, database
from app.agenda import gerar_ocorrencias
from app.models import Categoria, ContaPagar, ContaReceber, Despesa, Familia, Ocorrencia, Receita, Tarefa, Usuario
from app.routes import criar_categorias_padrao
from app.utils import atualizar_status_vencidos, calcular_parcelas, somar_meses


def valor(minimo, maximo):
    return Decimal(str(round(random.uniform(minimo, maximo), 2)))


def popular_demo():
    database.drop_all()
    database.create_all()
    random.seed(7)

    familia = Familia(nome="Família Demonstração", dia_fechamento=1, dias_alerta=7)
    admin = Usuario(familia=familia, nome="Ana Demo", email="demo@familia.com", papel="admin",
                    senha=bcrypt.generate_password_hash("demo12345").decode("utf-8"))
    membro = Usuario(familia=familia, nome="Bruno Demo", email="bruno@familia.com", papel="membro",
                     senha=bcrypt.generate_password_hash("demo12345").decode("utf-8"))
    database.session.add_all([familia, admin, membro])
    criar_categorias_padrao(familia)
    database.session.flush()

    cat = {c.nome: c for c in Categoria.query.filter_by(familia_id=familia.id)}
    metas = {"Moradia": 2200, "Alimentação": 1500, "Transporte": 600, "Lazer": 400, "Saúde": 500, "Educação": 800}
    for nome, meta in metas.items():
        cat[nome].meta_mensal = Decimal(meta)

    hoje = data_hoje()
    # 7 meses de histórico (6 anteriores + atual)
    for i in range(6, -1, -1):
        mes = somar_meses(hoje.replace(day=1), -i)
        limite = hoje.day if i == 0 else 28

        def dia(d):
            return mes.replace(day=min(d, limite))

        database.session.add_all([
            Receita(familia_id=familia.id, categoria=cat["Salário"], usuario=admin, descricao="Salário Ana",
                    valor=Decimal("6200.00"), data_recebimento=dia(5), conta_origem="Conta corrente"),
            Receita(familia_id=familia.id, categoria=cat["Salário"], usuario=membro, descricao="Salário Bruno",
                    valor=Decimal("4300.00"), data_recebimento=dia(6), conta_origem="Conta corrente"),
        ])
        if i % 2 == 0:
            database.session.add(Receita(familia_id=familia.id, categoria=cat["Rendimentos extras"], usuario=admin,
                                         descricao="Rendimento CDB", valor=valor(80, 220),
                                         data_recebimento=dia(20), conta_origem="Investimentos"))
        gastos = [("Moradia", "Aluguel", 1800, 1800, "Transferência", 10),
                  ("Moradia", "Condomínio", 420, 420, "Boleto", 10),
                  ("Alimentação", "Supermercado", 450, 700, "Cartão de crédito", 8),
                  ("Alimentação", "Feira e padaria", 120, 260, "Pix", 15),
                  ("Alimentação", "Supermercado", 300, 520, "Cartão de débito", 22),
                  ("Transporte", "Combustível", 250, 380, "Cartão de crédito", 12),
                  ("Transporte", "Aplicativo de transporte", 40, 120, "Cartão de crédito", 18),
                  ("Saúde", "Farmácia", 60, 220, "Cartão de débito", 14),
                  ("Educação", "Mensalidade escolar", 780, 780, "Boleto", 5),
                  ("Lazer", "Cinema e restaurante", 120, 380, "Cartão de crédito", 24),
                  ("Despesas fixas", "Internet e celular", 189.90, 189.90, "Débito automático", 15)]
        for categoria, desc, vmin, vmax, forma, d in gastos:
            if i == 0 and d > hoje.day:
                continue
            database.session.add(Despesa(familia_id=familia.id, categoria=cat[categoria], usuario=admin,
                                         descricao=desc, valor=valor(vmin, vmax), data_pagamento=dia(d),
                                         forma_pagamento=forma))

    # Compra parcelada no cartão: 10x, começou há 3 meses (parcelas passadas e futuras)
    for numero, dia, v in calcular_parcelas(Decimal("3290.00"), 10, somar_meses(hoje.replace(day=1), -3).replace(day=12)):
        database.session.add(Despesa(familia_id=familia.id, categoria=cat["Moradia"], usuario=admin,
                                     descricao="Geladeira nova", valor=v, data_pagamento=dia,
                                     forma_pagamento="Cartão de crédito parcelado", parcelamento_id="demo-geladeira",
                                     parcela_atual=numero, total_parcelas=10, valor_total=Decimal("3290.00")))

    # Contas a pagar: atrasada, próximas, recorrente e parcelada
    database.session.add_all([
        ContaPagar(familia_id=familia.id, categoria=cat["Moradia"], descricao="Conta de luz",
                   valor=Decimal("238.45"), data_vencimento=hoje - timedelta(days=2), recorrente=True,
                   data_competencia=somar_meses(hoje.replace(day=1), -1)),
        ContaPagar(familia_id=familia.id, categoria=cat["Moradia"], descricao="Conta de água",
                   valor=Decimal("96.30"), data_vencimento=hoje + timedelta(days=3), recorrente=True),
        ContaPagar(familia_id=familia.id, categoria=cat["Impostos e tributos"], descricao="IPVA — cota única",
                   valor=Decimal("1650.00"), data_vencimento=hoje + timedelta(days=25)),
    ])
    for n in range(10):
        venc = somar_meses(hoje.replace(day=1), n).replace(day=20)
        database.session.add(ContaPagar(familia_id=familia.id, categoria=cat["Transporte"],
                                        descricao="Parcela do seguro do carro", valor=Decimal("215.90"),
                                        data_vencimento=venc, parcela_atual=n + 1, total_parcelas=10))

    database.session.add_all([
        ContaReceber(familia_id=familia.id, categoria=cat["Serviços autônomos"], descricao="Projeto de design",
                     devedor="Cliente ACME", valor=Decimal("2800.00"), data_prevista=hoje + timedelta(days=6),
                     documento="Contrato 14/2026"),
        ContaReceber(familia_id=familia.id, categoria=cat["Reembolsos"], descricao="Reembolso consulta médica",
                     devedor="Plano de saúde", valor=Decimal("350.00"), data_prevista=hoje - timedelta(days=4)),
        ContaReceber(familia_id=familia.id, categoria=cat["Acordos e causas judiciais"],
                     descricao="Ação trabalhista — acordo", devedor="Empresa XYZ", valor=Decimal("12500.00"),
                     data_prevista=hoje + timedelta(days=90), documento="Processo 0001234-56.2025.5.02.0001",
                     observacoes="Pagamento previsto após homologação do acordo."),
    ])
    database.session.commit()
    atualizar_status_vencidos(familia.id)
    popular_tarefas_demo(familia, admin, membro, cat, hoje)
    print("Banco de demonstração criado.")
    print("  Login administrador: demo@familia.com / demo12345")
    print("  Login membro:        bruno@familia.com / demo12345")


def popular_tarefas_demo(familia, admin, membro, cat, hoje):
    """Rotinas diárias, semanais e pontuais, com 4 semanas de histórico (~75% feitas)."""
    inicio = hoje - timedelta(days=28)
    t = lambda **kw: Tarefa(familia_id=familia.id, **kw)  # noqa: E731
    tarefas = [
        t(titulo="Tomar o remédio da pressão", tipo="diaria", data=inicio, horario=time(8, 0), prioridade=3,
          categoria=cat["Saúde e remédios"], responsavel=admin,
          descricao="1 comprimido em jejum, com um copo d'água.\nCaixa na porta da geladeira."),
        t(titulo="Dar comida para o cachorro", tipo="diaria", data=inicio, horario=time(7, 30),
          categoria=cat["Casa"], responsavel=membro),
        t(titulo="Arrumar a cama", tipo="diaria", data=inicio, categoria=cat["Autocuidado"], prioridade=1),
        t(titulo="Revisar os gastos do dia", tipo="diaria", data=inicio, horario=time(21, 0),
          categoria=cat["Finanças"], responsavel=admin, descricao="Abrir Despesas e lançar o que foi gasto hoje."),
        t(titulo="Colocar o lixo reciclável na rua", tipo="semanal", dias=[1, 4], data=inicio, horario=time(19, 0),
          categoria=cat["Casa"], responsavel=membro),
        t(titulo="Feira da semana", tipo="semanal", dias=[5], data=inicio, horario=time(9, 0), categoria=cat["Casa"]),
        t(titulo="Aula de inglês", tipo="semanal", dias=[0, 2], data=inicio, horario=time(18, 30),
          categoria=cat["Estudos"], responsavel=admin),
        t(titulo="Ligar para a mãe", tipo="semanal", dias=[6], data=inicio, categoria=cat["Família"]),
        t(titulo="Regar as plantas", tipo="semanal", dias=[0, 3], data=inicio, categoria=cat["Casa"], prioridade=1),
        t(titulo="Renovar a receita do remédio", tipo="pontual", data=hoje - timedelta(days=5), prioridade=3,
          categoria=cat["Saúde e remédios"], responsavel=admin),
        t(titulo="Pagar a conta de luz", tipo="pontual", data=hoje, horario=time(12, 0),
          categoria=cat["Finanças"], descricao="Está em Contas a pagar: depois de pagar, dê baixa lá também."),
        t(titulo="Levar o carro na revisão", tipo="pontual", data=hoje + timedelta(days=3), horario=time(10, 0),
          categoria=cat["Casa"], responsavel=membro),
        t(titulo="Consulta no dentista", tipo="pontual", data=hoje + timedelta(days=8), horario=time(15, 30),
          categoria=cat["Saúde e remédios"], responsavel=admin),
        t(titulo="Entregar trabalho da pós", tipo="pontual", data=hoje - timedelta(days=9), categoria=cat["Estudos"]),
    ]
    database.session.add_all(tarefas)
    database.session.commit()
    gerar_ocorrencias(familia.id, inicio, hoje)
    for oc in Ocorrencia.query.filter(Ocorrencia.familia_id == familia.id, Ocorrencia.data < hoje):
        if oc.tarefa.titulo == "Renovar a receita do remédio":
            continue                                 # fica atrasada, para aparecer em "Ficaram para trás"
        sorteio = random.random()
        if sorteio < .76:
            oc.status, oc.concluida_por_id = "feita", (oc.tarefa.responsavel_id or random.choice([admin.id, membro.id]))
            oc.concluida_em = datetime.combine(oc.data, oc.tarefa.horario or time(12, 0), tzinfo=timezone.utc)
        elif sorteio < .84:
            oc.status = "pulada"
    # Últimos dias todos feitos, para a sequência começar com alguns dias
    for oc in Ocorrencia.query.filter(Ocorrencia.familia_id == familia.id,
                                      Ocorrencia.data.between(hoje - timedelta(days=3), hoje - timedelta(days=1))):
        if oc.tarefa.tipo != "pontual":
            oc.status, oc.concluida_por_id = "feita", oc.tarefa.responsavel_id or admin.id
            oc.concluida_em = datetime.combine(oc.data, time(12, 0), tzinfo=timezone.utc)
    # Hoje: as duas primeiras da manhã já feitas
    for oc in Ocorrencia.query.join(Tarefa).filter(Ocorrencia.familia_id == familia.id, Ocorrencia.data == hoje,
                                                   Tarefa.horario <= time(8, 0)):
        oc.status, oc.concluida_por_id = "feita", oc.tarefa.responsavel_id or admin.id
        oc.concluida_em = datetime.now(timezone.utc)
    database.session.commit()


# Migrações simples (o projeto não usa Alembic): colunas adicionadas depois da
# criação das tabelas. "IF NOT EXISTS" torna cada comando seguro de repetir.
MIGRACOES = [
    # compra parcelada no cartão de crédito
    "ALTER TABLE despesa ADD COLUMN IF NOT EXISTS parcelamento_id VARCHAR(32)",
    "ALTER TABLE despesa ADD COLUMN IF NOT EXISTS parcela_atual SMALLINT",
    "ALTER TABLE despesa ADD COLUMN IF NOT EXISTS total_parcelas SMALLINT",
    "ALTER TABLE despesa ADD COLUMN IF NOT EXISTS valor_total NUMERIC(12, 2)",
    "CREATE INDEX IF NOT EXISTS ix_despesa_parcelamento_id ON despesa (parcelamento_id)",
]


def migrar():
    if database.engine.dialect.name != "postgresql":
        return
    with database.engine.begin() as conexao:
        for comando in MIGRACOES:
            conexao.execute(database.text(comando))
    print(f"Migrações aplicadas ({len(MIGRACOES)} comandos).")


with app.app_context():
    if "--demo" in sys.argv:
        popular_demo()
    else:
        database.create_all()
        migrar()
        print("Tabelas criadas (as existentes foram mantidas).")
