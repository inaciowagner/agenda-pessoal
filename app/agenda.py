"""
Regras de negócio da agenda de tarefas.

As funções de calendário (`ocorre_em`, `datas_no_periodo`) são puras: não tocam
no banco e são testadas em tests/test_agenda.py. As demais geram e consultam
ocorrências sempre filtrando pela família.

Ocorrências são geradas sob demanda (ao abrir Hoje, Semana, Dashboard ou
Relatórios), sem job em segundo plano — funciona igual em servidor comum e em
serverless (Vercel).
"""

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError

from app import data_hoje, database
from app.models import Ocorrencia, Tarefa

LIMITE_SEQUENCIA = 90      # dias olhados para trás ao calcular a sequência


# ------------------------------------------------------------------ calendário (puro)
def ocorre_em(tarefa, dia):
    """A tarefa acontece neste dia?"""
    if dia < tarefa.data or (tarefa.data_fim and dia > tarefa.data_fim):
        return False
    if tarefa.tipo == "diaria":
        return True
    if tarefa.tipo == "semanal":
        return dia.weekday() in tarefa.dias
    return dia == tarefa.data   # pontual


def datas_no_periodo(tarefa, inicio, fim):
    """Dias entre `inicio` e `fim` (inclusive) em que a tarefa acontece."""
    if tarefa.tipo == "pontual":
        return [tarefa.data] if inicio <= tarefa.data <= fim else []
    dia, datas = max(inicio, tarefa.data), []
    ultimo = min(fim, tarefa.data_fim) if tarefa.data_fim else fim
    while dia <= ultimo:
        if ocorre_em(tarefa, dia):
            datas.append(dia)
        dia += timedelta(days=1)
    return datas


def inicio_da_semana(dia):
    """Segunda-feira da semana de `dia`."""
    return dia - timedelta(days=dia.weekday())


# ------------------------------------------------------------------ geração de ocorrências
def gerar_ocorrencias(familia_id, inicio, fim):
    """Cria (se ainda não existirem) as ocorrências das tarefas ativas entre `inicio` e `fim`."""
    tarefas = Tarefa.query.filter(Tarefa.familia_id == familia_id, Tarefa.ativa.is_(True),
                                  Tarefa.data <= fim).all()
    if not tarefas:
        return 0
    existentes = {(t, d) for t, d in database.session.query(Ocorrencia.tarefa_id, Ocorrencia.data).filter(
        Ocorrencia.familia_id == familia_id, Ocorrencia.data.between(inicio, fim))}
    novas = [Ocorrencia(familia_id=familia_id, tarefa_id=t.id, data=d)
             for t in tarefas for d in datas_no_periodo(t, inicio, fim) if (t.id, d) not in existentes]
    if novas:
        database.session.add_all(novas)
        try:
            database.session.commit()
        except IntegrityError:          # outra requisição gerou as mesmas ao mesmo tempo
            database.session.rollback()
    return len(novas)


def sincronizar_tarefa(tarefa):
    """
    Depois de editar uma tarefa: remove as ocorrências futuras ainda pendentes
    que deixaram de valer (outro dia da semana, outra data, tarefa inativa...).
    O histórico (passado, feitas, puladas) é preservado.
    """
    hoje = data_hoje()
    for oc in tarefa.ocorrencias.filter(Ocorrencia.data >= hoje, Ocorrencia.status == "pendente"):
        if not tarefa.ativa or not ocorre_em(tarefa, oc.data):
            database.session.delete(oc)
    database.session.commit()


# ------------------------------------------------------------------ ações sobre ocorrências
def concluir(ocorrencia, usuario):
    ocorrencia.status = "feita"
    ocorrencia.concluida_em = datetime.now(timezone.utc)
    ocorrencia.concluida_por_id = usuario.id


def desfazer(ocorrencia):
    ocorrencia.status = "pendente"
    ocorrencia.concluida_em = ocorrencia.concluida_por_id = None


def pular(ocorrencia):
    ocorrencia.status = "pulada"
    ocorrencia.concluida_em = ocorrencia.concluida_por_id = None


def adiar(ocorrencia):
    """
    Empurra a tarefa para amanhã.

    - pontual: a ocorrência fica como "adiada" e a tarefa passa para amanhã;
    - recorrente: a de hoje fica "adiada" e cria-se uma extra amanhã, a não ser
      que amanhã já seja um dia normal da tarefa (aí basta marcar como pulada).
    Devolve a data para onde foi adiada (ou None).
    """
    amanha = max(ocorrencia.data, data_hoje()) + timedelta(days=1)
    tarefa = ocorrencia.tarefa
    ja_existe = tarefa.ocorrencias.filter(Ocorrencia.data == amanha).first()
    if tarefa.tipo == "pontual":
        tarefa.data = amanha
    elif ja_existe or ocorre_em(tarefa, amanha):
        pular(ocorrencia)
        return None
    ocorrencia.status = "adiada"
    if not ja_existe:
        database.session.add(Ocorrencia(familia_id=tarefa.familia_id, tarefa_id=tarefa.id, data=amanha))
    return amanha


# ------------------------------------------------------------------ consultas
def _ordem(oc):
    """Ordena por horário (sem horário vai para o fim), depois prioridade alta primeiro."""
    h = oc.tarefa.horario
    return (h is None, h or datetime.min.time(), -oc.tarefa.prioridade, oc.tarefa.titulo.lower())


def ocorrencias_do_dia(familia_id, dia, responsavel_id=None):
    gerar_ocorrencias(familia_id, dia, dia)
    consulta = Ocorrencia.query.join(Tarefa).filter(Ocorrencia.familia_id == familia_id, Ocorrencia.data == dia,
                                                    Ocorrencia.status != "adiada")
    if responsavel_id:
        consulta = consulta.filter((Tarefa.responsavel_id == responsavel_id) | Tarefa.responsavel_id.is_(None))
    return sorted(consulta.all(), key=_ordem)


def pontuais_atrasadas(familia_id, responsavel_id=None):
    """Tarefas pontuais de dias anteriores que continuam pendentes."""
    consulta = Ocorrencia.query.join(Tarefa).filter(
        Ocorrencia.familia_id == familia_id, Ocorrencia.status == "pendente",
        Ocorrencia.data < data_hoje(), Tarefa.tipo == "pontual", Tarefa.ativa.is_(True))
    if responsavel_id:
        consulta = consulta.filter((Tarefa.responsavel_id == responsavel_id) | Tarefa.responsavel_id.is_(None))
    return consulta.order_by(Ocorrencia.data).all()


def ocorrencias_da_semana(familia_id, segunda):
    """{dia: [ocorrências]} de segunda a domingo."""
    domingo = segunda + timedelta(days=6)
    gerar_ocorrencias(familia_id, segunda, domingo)
    semana = {segunda + timedelta(days=i): [] for i in range(7)}
    for oc in Ocorrencia.query.join(Tarefa).filter(Ocorrencia.familia_id == familia_id,
                                                   Ocorrencia.data.between(segunda, domingo),
                                                   Ocorrencia.status != "adiada"):
        semana[oc.data].append(oc)
    for lista in semana.values():
        lista.sort(key=_ordem)
    return semana


def taxa(feitas, total):
    return round(feitas / total * 100) if total else None


def resumo_periodo(familia_id, inicio, fim):
    """
    Estatísticas de conclusão no período (até hoje — o futuro ainda não conta).
    Adiadas não entram no total: a tarefa foi remarcada e conta no novo dia.
    """
    fim = min(fim, data_hoje())
    vazio = {"total": 0, "feitas": 0, "puladas": 0, "pendentes": 0, "taxa": None, "por_tipo": {},
             "por_categoria": [], "por_responsavel": [], "por_dia": [], "mais_adiadas": [], "ocorrencias": []}
    if fim < inicio:
        return vazio
    gerar_ocorrencias(familia_id, inicio, fim)
    ocorrencias = (Ocorrencia.query.join(Tarefa)
                   .filter(Ocorrencia.familia_id == familia_id, Ocorrencia.data.between(inicio, fim))
                   .order_by(Ocorrencia.data, Tarefa.titulo).all())
    validas = [o for o in ocorrencias if o.status != "adiada"]
    contagem = Counter(o.status for o in validas)

    def agrupar(chave):
        grupos = defaultdict(lambda: [0, 0])
        for o in validas:
            g = grupos[chave(o)]
            g[0] += 1
            g[1] += o.status == "feita"
        return grupos

    por_tipo = {t: {"total": n, "feitas": f, "taxa": taxa(f, n)} for t, (n, f) in agrupar(lambda o: o.tarefa.tipo).items()}
    por_categoria = sorted(({"categoria": c, "total": n, "feitas": f, "taxa": taxa(f, n)}
                            for c, (n, f) in agrupar(lambda o: o.tarefa.categoria).items()),
                           key=lambda x: (-x["total"], x["categoria"].nome if x["categoria"] else "~"))
    por_responsavel = sorted(({"responsavel": r, "total": n, "feitas": f, "taxa": taxa(f, n)}
                              for r, (n, f) in agrupar(lambda o: o.tarefa.responsavel).items()),
                             key=lambda x: -x["total"])
    dias = agrupar(lambda o: o.data)
    por_dia, dia = [], inicio
    while dia <= fim:
        n, f = dias.get(dia, (0, 0))
        por_dia.append({"dia": dia, "total": n, "feitas": f})
        dia += timedelta(days=1)
    adiadas = Counter(o.tarefa for o in ocorrencias if o.status in ("adiada", "pulada"))
    return {"total": len(validas), "feitas": contagem["feita"], "puladas": contagem["pulada"],
            "pendentes": contagem["pendente"], "taxa": taxa(contagem["feita"], len(validas)),
            "por_tipo": por_tipo, "por_categoria": por_categoria, "por_responsavel": por_responsavel,
            "por_dia": por_dia, "mais_adiadas": adiadas.most_common(5), "ocorrencias": ocorrencias}


def sequencia_dias(familia_id):
    """
    Quantos dias seguidos (até ontem, ou até hoje se já está tudo feito) a família
    concluiu todas as tarefas do dia. Dias sem tarefas não quebram a sequência.
    """
    hoje = data_hoje()
    inicio = hoje - timedelta(days=LIMITE_SEQUENCIA)
    gerar_ocorrencias(familia_id, inicio, hoje)
    por_dia = defaultdict(lambda: [0, 0])
    for data, status in database.session.query(Ocorrencia.data, Ocorrencia.status).filter(
            Ocorrencia.familia_id == familia_id, Ocorrencia.data.between(inicio, hoje),
            Ocorrencia.status != "adiada"):
        por_dia[data][0] += 1
        por_dia[data][1] += status in ("feita", "pulada")   # pular conscientemente não quebra a sequência
    total_hoje, ok_hoje = por_dia.get(hoje, (0, 0))
    dia = hoje if total_hoje and total_hoje == ok_hoje else hoje - timedelta(days=1)
    seguidos = 0
    while dia >= inicio:
        total, ok = por_dia.get(dia, (0, 0))
        if total:
            if ok < total:
                break
            seguidos += 1
        dia -= timedelta(days=1)
    return seguidos
