"""Testes do dashboard unificado e dos relatórios de tarefas + finanças."""

from datetime import timedelta

from app import data_hoje, database
from app.agenda import concluir, ocorrencias_do_dia
from app.models import Tarefa
from app.routes import _serie_tarefas


def _tarefa_feita_hoje(familia, usuario):
    database.session.add(Tarefa(familia_id=familia.id, titulo="Remédio", tipo="diaria", data=data_hoje()))
    database.session.commit()
    oc = ocorrencias_do_dia(familia.id, data_hoje())[0]
    concluir(oc, usuario)
    database.session.commit()


def test_dashboard_mostra_tarefas_e_financas(cliente, familia):
    _tarefa_feita_hoje(*familia)
    html = cliente.get("/").get_data(as_text=True)
    assert "1 de 1" in html and "Tarefas" in html and "Finanças" in html
    assert "grafico-tarefas" in html


def test_relatorio_filtra_conteudo(cliente, familia):
    _tarefa_feita_hoje(*familia)
    so_tarefas = cliente.get("/relatorios?conteudo=tarefas").get_data(as_text=True)
    assert "Taxa de conclusão" in so_tarefas and "Fluxo de caixa mensal" not in so_tarefas
    so_financas = cliente.get("/relatorios?conteudo=financas").get_data(as_text=True)
    assert "Taxa de conclusão" not in so_financas and "Fluxo de caixa mensal" in so_financas


def test_exporta_csv_de_tarefas_e_pdf(cliente, familia):
    _tarefa_feita_hoje(*familia)
    csv = cliente.get("/relatorios/tarefas.csv").get_data(as_text=True)
    assert csv.splitlines()[1].endswith(";Diária;;;Feita;Ana Teste")
    pdf = cliente.get("/relatorios/pdf?conteudo=tarefas")
    assert pdf.mimetype == "application/pdf" and pdf.data.startswith(b"%PDF")


def test_serie_de_tarefas_agrupa_por_semana_em_periodos_longos():
    inicio = data_hoje() - timedelta(days=89)
    por_dia = [{"dia": inicio + timedelta(days=i), "total": 2, "feitas": 1} for i in range(90)]
    serie = _serie_tarefas(por_dia)
    assert 13 <= len(serie) <= 14
    assert sum(s["total"] for s in serie) == 180 and sum(s["feitas"] for s in serie) == 90
    assert len(_serie_tarefas(por_dia[:30])) == 30


def test_pagina_403_usa_ilustracao_propria(app):
    from app.routes import acesso_negado
    with app.test_request_context("/qualquer"):
        html, codigo = acesso_negado(None)
    assert codigo == 403 and "erro-403.svg" in html and "Ir para o login" in html
