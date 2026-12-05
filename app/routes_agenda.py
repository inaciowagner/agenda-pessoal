"""
Rotas da agenda de tarefas:

    /hoje                 foco do dia: o que fazer agora, atrasadas e feitas
    /semana               visão de 7 dias (segunda a domingo)
    /tarefas              cadastro das tarefas (diárias, semanais e pontuais)
    /ocorrencias/<id>/... ações rápidas: concluir, desfazer, adiar, pular

Mesmas regras do financeiro: tudo filtrado pela família do usuário logado e
toda alteração via POST com CSRF.
"""

from datetime import date, timedelta
from urllib.parse import urlsplit

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app import app, data_hoje, database
from app.agenda import (adiar, concluir, desfazer, inicio_da_semana, ocorrencias_da_semana, ocorrencias_do_dia,
                        pontuais_atrasadas, pular, sincronizar_tarefa)
from app.forms import FormTarefa, FormTarefaRapida
from app.models import (DIAS_SEMANA, PRIORIDADES, STATUS_OCORRENCIA, TIPOS_TAREFA, Categoria, ContaPagar,
                        Ocorrencia, Tarefa, Usuario)
from app.utils import obter_da_familia, opcoes_categorias


def _voltar(padrao="hoje"):
    """Volta para a página de origem (só caminhos internos) ou para `padrao`."""
    if request.referrer:
        partes = urlsplit(request.referrer)
        if partes.netloc == request.host and partes.path.startswith("/"):
            return partes.path + (f"?{partes.query}" if partes.query else "")
    return url_for(padrao)


def _filtro_responsavel():
    """?minhas=1 mostra só as tarefas do usuário logado (e as sem responsável)."""
    return current_user.id if request.args.get("minhas") == "1" else None


def contas_do_dia(familia_id):
    """Contas a pagar vencidas ou vencendo hoje: aparecem como lembrete na tela Hoje."""
    return (ContaPagar.query.filter(ContaPagar.familia_id == familia_id,
                                    ContaPagar.status.in_(["Pendente", "Atrasado"]),
                                    ContaPagar.data_vencimento <= data_hoje())
            .order_by(ContaPagar.data_vencimento).all())


@app.context_processor
def injetar_agenda():
    return {"TIPOS_TAREFA": TIPOS_TAREFA, "STATUS_OCORRENCIA": STATUS_OCORRENCIA, "PRIORIDADES": PRIORIDADES,
            "DIAS_SEMANA": DIAS_SEMANA}


# =========================================================== HOJE
@app.route("/hoje")
@login_required
def hoje():
    familia = current_user.familia
    dia = data_hoje()
    responsavel = _filtro_responsavel()
    ocorrencias = ocorrencias_do_dia(familia.id, dia, responsavel)
    pendentes = [o for o in ocorrencias if o.status == "pendente"]
    concluidas = [o for o in ocorrencias if o.status in ("feita", "pulada")]
    feitas = sum(o.feita for o in ocorrencias)
    return render_template("agenda/hoje.html", dia=dia, pendentes=pendentes, concluidas=concluidas,
                           atrasadas=pontuais_atrasadas(familia.id, responsavel), total=len(ocorrencias),
                           feitas=feitas, contas=contas_do_dia(familia.id), form_rapido=FormTarefaRapida(),
                           minhas=bool(responsavel), moeda=familia.moeda)


@app.route("/tarefas/rapida", methods=["POST"])
@login_required
def tarefa_rapida():
    form = FormTarefaRapida()
    if form.validate_on_submit():
        database.session.add(Tarefa(familia_id=current_user.familia_id, titulo=form.titulo.data.strip(),
                                    tipo="pontual", data=data_hoje()))
        database.session.commit()
        flash("Anotado! A tarefa já está na lista de hoje.", "sucesso")
    else:
        flash("Escreva a tarefa antes de adicionar.", "alerta")
    return redirect(_voltar())


# =========================================================== SEMANA
@app.route("/semana")
@login_required
def semana():
    try:
        referencia = date.fromisoformat(request.args.get("dia", ""))
    except ValueError:
        referencia = data_hoje()
    segunda = inicio_da_semana(referencia)
    dias = ocorrencias_da_semana(current_user.familia_id, segunda)
    todas = [o for lista in dias.values() for o in lista if o.data <= data_hoje()]
    return render_template("agenda/semana.html", dias=dias, segunda=segunda, domingo=segunda + timedelta(days=6),
                           anterior=segunda - timedelta(days=7), proxima=segunda + timedelta(days=7),
                           feitas=sum(o.feita for o in todas), ate_hoje=len(todas))


# =========================================================== AÇÕES NAS OCORRÊNCIAS
@app.route("/ocorrencias/<int:id_ocorrencia>/<acao>", methods=["POST"])
@login_required
def ocorrencia_acao(id_ocorrencia, acao):
    oc = obter_da_familia(Ocorrencia, id_ocorrencia)
    if acao == "concluir":
        concluir(oc, current_user)
        mensagem = f"✔ “{oc.tarefa.titulo}” feita. Muito bem!"
    elif acao == "desfazer":
        desfazer(oc)
        mensagem = f"“{oc.tarefa.titulo}” voltou para a lista."
    elif acao == "pular":
        pular(oc)
        mensagem = f"“{oc.tarefa.titulo}” pulada neste dia."
    elif acao == "adiar":
        nova = adiar(oc)
        mensagem = (f"“{oc.tarefa.titulo}” adiada para {nova:%d/%m}." if nova
                    else f"“{oc.tarefa.titulo}” fica para a próxima vez.")
    else:
        return redirect(_voltar())
    database.session.commit()
    flash(mensagem, "sucesso")
    return redirect(_voltar())


# =========================================================== CADASTRO DE TAREFAS
@app.route("/tarefas")
@login_required
def tarefas():
    tipo = request.args.get("tipo", "")
    situacao = request.args.get("situacao", "ativas")
    consulta = Tarefa.query.filter_by(familia_id=current_user.familia_id)
    if tipo in TIPOS_TAREFA:
        consulta = consulta.filter(Tarefa.tipo == tipo)
    if situacao == "ativas":
        consulta = consulta.filter(Tarefa.ativa.is_(True))
    elif situacao == "inativas":
        consulta = consulta.filter(Tarefa.ativa.is_(False))
    lista = consulta.order_by(Tarefa.ativa.desc(), Tarefa.horario.is_(None), Tarefa.horario,
                              Tarefa.prioridade.desc(), Tarefa.titulo).all()
    grupos = {t: [x for x in lista if x.tipo == t] for t in TIPOS_TAREFA}
    return render_template("agenda/tarefas.html", grupos=grupos, tipo=tipo, situacao=situacao, total=len(lista))


def _opcoes_formulario(form, tarefa):
    form.categoria_id.choices = [(0, "Sem categoria")] + opcoes_categorias(
        "tarefa", incluir_id=tarefa.categoria_id if tarefa else None)
    form.responsavel_id.choices = [(0, "Qualquer pessoa da família")] + [
        (u.id, u.nome) for u in Usuario.query.filter_by(familia_id=current_user.familia_id, ativo=True)
        .order_by(Usuario.nome)]


@app.route("/tarefas/nova", methods=["GET", "POST"])
@app.route("/tarefas/<int:id_tarefa>/editar", methods=["GET", "POST"])
@login_required
def tarefa_form(id_tarefa=None):
    tarefa = obter_da_familia(Tarefa, id_tarefa) if id_tarefa else None
    form = FormTarefa(obj=tarefa)
    _opcoes_formulario(form, tarefa)
    if request.method == "GET":
        if tarefa:
            form.categoria_id.data = tarefa.categoria_id or 0
            form.responsavel_id.data = tarefa.responsavel_id or 0
        elif request.args.get("tipo") in TIPOS_TAREFA:
            form.tipo.data = request.args["tipo"]
        if not tarefa and request.args.get("data"):
            try:
                form.data.data = date.fromisoformat(request.args["data"])
            except ValueError:
                pass
    if form.validate_on_submit():
        if form.categoria_id.data:
            obter_da_familia(Categoria, form.categoria_id.data)
        if form.responsavel_id.data:
            obter_da_familia(Usuario, form.responsavel_id.data)
        if tarefa is None:
            tarefa = Tarefa(familia_id=current_user.familia_id)
            database.session.add(tarefa)
        tarefa.titulo = form.titulo.data.strip()
        tarefa.descricao = form.descricao.data or None
        tarefa.tipo = form.tipo.data
        tarefa.dias = form.dias.data if form.tipo.data == "semanal" else []
        tarefa.data = form.data.data
        tarefa.data_fim = form.data_fim.data if form.tipo.data != "pontual" else None
        tarefa.horario = form.horario.data
        tarefa.prioridade = form.prioridade.data
        tarefa.categoria_id = form.categoria_id.data or None
        tarefa.responsavel_id = form.responsavel_id.data or None
        tarefa.ativa = form.ativa.data
        database.session.commit()
        sincronizar_tarefa(tarefa)
        flash("Tarefa salva.", "sucesso")
        return redirect(request.args.get("voltar") == "hoje" and url_for("hoje") or url_for("tarefas"))
    return render_template("agenda/tarefa_form.html", form=form, tarefa=tarefa,
                           titulo="Editar tarefa" if tarefa else "Nova tarefa")


@app.route("/tarefas/<int:id_tarefa>/alternar", methods=["POST"])
@login_required
def tarefa_alternar(id_tarefa):
    tarefa = obter_da_familia(Tarefa, id_tarefa)
    tarefa.ativa = not tarefa.ativa
    database.session.commit()
    sincronizar_tarefa(tarefa)
    flash(f"Tarefa {'reativada' if tarefa.ativa else 'pausada'}.", "sucesso")
    return redirect(_voltar("tarefas"))


@app.route("/tarefas/<int:id_tarefa>/excluir", methods=["POST"])
@login_required
def tarefa_excluir(id_tarefa):
    tarefa = obter_da_familia(Tarefa, id_tarefa)
    database.session.delete(tarefa)
    database.session.commit()
    flash("Tarefa excluída (com o histórico dela).", "sucesso")
    return redirect(url_for("tarefas"))
