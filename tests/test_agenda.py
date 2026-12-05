"""Testes das regras da agenda (app/agenda.py) e das rotas de tarefas."""

from datetime import date, timedelta

from app import data_hoje, database
from app.agenda import (adiar, concluir, datas_no_periodo, gerar_ocorrencias, inicio_da_semana, ocorre_em,
                        ocorrencias_do_dia, pontuais_atrasadas, resumo_periodo, sequencia_dias, sincronizar_tarefa)
from app.models import Ocorrencia, Tarefa
from tests.conftest import criar_familia

SEG = date(2026, 11, 30)   # uma segunda-feira


def nova_tarefa(familia_id, **campos):
    tarefa = Tarefa(familia_id=familia_id, titulo=campos.pop("titulo", "Tarefa"), **campos)
    database.session.add(tarefa)
    database.session.commit()
    return tarefa


# ------------------------------------------------------------------ calendário (sem banco)
def test_diaria_ocorre_todo_dia_dentro_do_periodo():
    t = Tarefa(tipo="diaria", data=SEG, data_fim=SEG + timedelta(days=3))
    assert not ocorre_em(t, SEG - timedelta(days=1))
    assert all(ocorre_em(t, SEG + timedelta(days=i)) for i in range(4))
    assert not ocorre_em(t, SEG + timedelta(days=4))


def test_semanal_ocorre_so_nos_dias_marcados():
    t = Tarefa(tipo="semanal", data=SEG)
    t.dias = [0, 2, 4]                       # seg, qua, sex
    assert t.dias_semana == "0,2,4"
    datas = datas_no_periodo(t, SEG, SEG + timedelta(days=13))
    assert [d.weekday() for d in datas] == [0, 2, 4, 0, 2, 4]


def test_pontual_ocorre_uma_vez():
    t = Tarefa(tipo="pontual", data=SEG + timedelta(days=2))
    assert datas_no_periodo(t, SEG, SEG + timedelta(days=6)) == [SEG + timedelta(days=2)]
    assert datas_no_periodo(t, SEG + timedelta(days=3), SEG + timedelta(days=6)) == []


def test_descricao_da_recorrencia():
    t = Tarefa(tipo="semanal", data=SEG)
    t.dias = [4, 0, 1, 2, 3]
    assert t.descricao_recorrencia == "Dias úteis"
    t.dias = [1, 3]
    assert t.descricao_recorrencia == "Ter, Qui"


def test_inicio_da_semana_e_segunda():
    assert inicio_da_semana(SEG + timedelta(days=6)) == SEG
    assert inicio_da_semana(SEG) == SEG


# ------------------------------------------------------------------ geração e sincronização
def test_gerar_ocorrencias_nao_duplica(familia):
    fam, _ = familia
    nova_tarefa(fam.id, tipo="diaria", data=SEG)
    assert gerar_ocorrencias(fam.id, SEG, SEG + timedelta(days=6)) == 7
    assert gerar_ocorrencias(fam.id, SEG, SEG + timedelta(days=6)) == 0
    assert Ocorrencia.query.count() == 7


def test_tarefa_inativa_nao_gera(familia):
    fam, _ = familia
    nova_tarefa(fam.id, tipo="diaria", data=SEG, ativa=False)
    assert gerar_ocorrencias(fam.id, SEG, SEG + timedelta(days=6)) == 0


def test_sincronizar_remove_futuras_que_nao_valem_mais_e_preserva_historico(familia):
    fam, usuario = familia
    hoje = data_hoje()
    t = nova_tarefa(fam.id, tipo="diaria", data=hoje - timedelta(days=2))
    gerar_ocorrencias(fam.id, hoje - timedelta(days=2), hoje + timedelta(days=6))
    passada = t.ocorrencias.filter(Ocorrencia.data == hoje - timedelta(days=1)).one()
    concluir(passada, usuario)
    database.session.commit()

    t.tipo, t.dias = "semanal", [(hoje + timedelta(days=1)).weekday()]   # passa a ser só 1 dia por semana
    sincronizar_tarefa(t)
    futuras = t.ocorrencias.filter(Ocorrencia.data >= hoje).all()
    assert [o.data for o in futuras] == [hoje + timedelta(days=1)]
    assert passada.status == "feita"                               # histórico intacto


# ------------------------------------------------------------------ ações
def test_adiar_pontual_move_para_amanha(familia):
    fam, _ = familia
    hoje = data_hoje()
    t = nova_tarefa(fam.id, tipo="pontual", data=hoje)
    oc = ocorrencias_do_dia(fam.id, hoje)[0]
    assert adiar(oc) == hoje + timedelta(days=1)
    database.session.commit()
    assert oc.status == "adiada" and t.data == hoje + timedelta(days=1)
    assert ocorrencias_do_dia(fam.id, hoje) == []                  # some da lista de hoje
    assert [o.tarefa for o in ocorrencias_do_dia(fam.id, hoje + timedelta(days=1))] == [t]


def test_adiar_diaria_vira_pulada(familia):
    fam, _ = familia
    hoje = data_hoje()
    nova_tarefa(fam.id, tipo="diaria", data=hoje)
    oc = ocorrencias_do_dia(fam.id, hoje)[0]
    assert adiar(oc) is None                                      # amanhã ela já acontece normalmente
    assert oc.status == "pulada"


def test_so_pontuais_ficam_atrasadas(familia):
    fam, _ = familia
    hoje = data_hoje()
    nova_tarefa(fam.id, titulo="Diária", tipo="diaria", data=hoje - timedelta(days=5))
    p = nova_tarefa(fam.id, titulo="Pontual", tipo="pontual", data=hoje - timedelta(days=3))
    gerar_ocorrencias(fam.id, hoje - timedelta(days=5), hoje)
    assert [o.tarefa for o in pontuais_atrasadas(fam.id)] == [p]


# ------------------------------------------------------------------ estatísticas
def test_resumo_periodo_calcula_taxa_e_ignora_adiadas(familia):
    fam, usuario = familia
    hoje = data_hoje()
    inicio = hoje - timedelta(days=3)
    nova_tarefa(fam.id, tipo="diaria", data=inicio)               # 4 ocorrências até hoje
    gerar_ocorrencias(fam.id, inicio, hoje)
    ocs = Ocorrencia.query.order_by(Ocorrencia.data).all()
    concluir(ocs[0], usuario)
    concluir(ocs[1], usuario)
    ocs[2].status = "adiada"
    database.session.commit()
    r = resumo_periodo(fam.id, inicio, hoje + timedelta(days=10))  # futuro não conta
    assert (r["total"], r["feitas"], r["taxa"]) == (3, 2, 67)
    assert r["por_tipo"]["diaria"]["feitas"] == 2


def test_sequencia_conta_dias_completos_e_ignora_dias_sem_tarefa(familia):
    fam, usuario = familia
    hoje = data_hoje()
    t = nova_tarefa(fam.id, tipo="semanal", data=hoje - timedelta(days=10))
    t.dias = [(hoje - timedelta(days=d)).weekday() for d in (1, 2, 4, 5)]
    database.session.commit()
    gerar_ocorrencias(fam.id, hoje - timedelta(days=10), hoje)
    for oc in t.ocorrencias.filter(Ocorrencia.data >= hoje - timedelta(days=5)):
        if oc.data != hoje - timedelta(days=5):
            concluir(oc, usuario)
    database.session.commit()
    # dias 1, 2 e 4 feitos (3 é dia sem tarefa e não quebra); dia 5 ficou pendente e quebra
    assert sequencia_dias(fam.id) == 3


# ------------------------------------------------------------------ rotas
def test_paginas_da_agenda_exigem_login(app):
    c = app.test_client()
    for url in ("/hoje", "/semana", "/tarefas", "/tarefas/nova"):
        assert c.get(url).status_code == 302


def test_paginas_da_agenda_abrem(cliente, familia):
    nova_tarefa(familia[0].id, tipo="diaria", data=data_hoje(), titulo="Beber água")
    for url in ("/hoje", "/semana", "/tarefas", "/tarefas/nova", "/", "/relatorios"):
        resposta = cliente.get(url)
        assert resposta.status_code == 200, url
    assert "Beber água" in cliente.get("/hoje").get_data(as_text=True)


def test_hoje_sem_tarefas_mostra_estado_vazio(cliente):
    html = cliente.get("/hoje").get_data(as_text=True)
    assert "vazio-tarefas.svg" in html and "Nenhuma tarefa para hoje" in html


def test_captura_rapida_cria_pontual_para_hoje(cliente, familia):
    cliente.post("/tarefas/rapida", data={"titulo": "Comprar pão"})
    t = Tarefa.query.one()
    assert (t.titulo, t.tipo, t.data) == ("Comprar pão", "pontual", data_hoje())


def test_concluir_pela_rota(cliente, familia):
    nova_tarefa(familia[0].id, tipo="diaria", data=data_hoje())
    oc = ocorrencias_do_dia(familia[0].id, data_hoje())[0]
    assert cliente.post(f"/ocorrencias/{oc.id}/concluir").status_code == 302
    database.session.refresh(oc)
    assert oc.status == "feita" and oc.concluida_por_id == familia[1].id


def test_formulario_exige_dias_na_semanal(cliente):
    resposta = cliente.post("/tarefas/nova", data={"titulo": "Academia", "tipo": "semanal", "prioridade": "2",
                                                   "data": data_hoje().isoformat(), "categoria_id": "0",
                                                   "responsavel_id": "0"})
    assert resposta.status_code == 200
    assert "Escolha pelo menos um dia" in resposta.get_data(as_text=True)
    assert Tarefa.query.count() == 0


def test_outra_familia_nao_acessa_tarefas_alheias(cliente, app):
    outra, _ = criar_familia("Outra", "bob@teste.com")
    t = nova_tarefa(outra.id, tipo="diaria", data=data_hoje())
    oc = ocorrencias_do_dia(outra.id, data_hoje())[0]
    assert cliente.get(f"/tarefas/{t.id}/editar").status_code == 404
    assert cliente.post(f"/ocorrencias/{oc.id}/concluir").status_code == 404
    assert cliente.post(f"/tarefas/{t.id}/excluir").status_code == 404
