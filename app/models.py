"""
Modelos relacionais (PostgreSQL via SQLAlchemy).

Regras gerais:
- Todo dado financeiro pertence a uma Familia (multiusuário: vários membros
  enxergam os mesmos lançamentos, cada família só enxerga os seus).
- Valores monetários usam Numeric(12, 2) — nunca Float.
- Índices compostos (familia_id, data) aceleram as consultas por período.
"""

from datetime import datetime, timezone

from flask_login import UserMixin

from app import data_hoje, database, login_manager

DINHEIRO = database.Numeric(12, 2)


def agora():
    return datetime.now(timezone.utc)


@login_manager.user_loader
def load_usuario(id_usuario):
    """Retorna o usuário logado (usado pelo Flask-Login)."""
    return database.session.get(Usuario, int(id_usuario))


class Familia(database.Model):
    """Agrupa os membros e guarda as preferências gerais do sistema."""
    id = database.Column(database.Integer, primary_key=True)
    nome = database.Column(database.String(120), nullable=False)
    moeda = database.Column(database.String(3), nullable=False, default="BRL")
    dia_fechamento = database.Column(database.SmallInteger, nullable=False, default=1)  # 1..28
    dias_alerta = database.Column(database.SmallInteger, nullable=False, default=5)     # aviso de vencimento
    criado_em = database.Column(database.DateTime(timezone=True), nullable=False, default=agora)

    membros = database.relationship("Usuario", back_populates="familia", lazy=True)
    categorias = database.relationship("Categoria", back_populates="familia", lazy=True)


class Usuario(database.Model, UserMixin):
    id = database.Column(database.Integer, primary_key=True)
    familia_id = database.Column(database.Integer, database.ForeignKey("familia.id", ondelete="CASCADE"),
                                 nullable=False, index=True)
    nome = database.Column(database.String(120), nullable=False)
    email = database.Column(database.String(160), nullable=False, unique=True)
    senha = database.Column(database.String(128), nullable=False)          # hash bcrypt
    papel = database.Column(database.String(10), nullable=False, default="membro")  # admin | membro
    ativo = database.Column(database.Boolean, nullable=False, default=True)
    criado_em = database.Column(database.DateTime(timezone=True), nullable=False, default=agora)

    familia = database.relationship("Familia", back_populates="membros")

    @property
    def is_active(self):  # Flask-Login bloqueia o login de membros inativados
        return self.ativo

    @property
    def eh_admin(self):
        return self.papel == "admin"


class Categoria(database.Model):
    """Categoria personalizável de receita, despesa ou tarefa."""
    __table_args__ = (
        database.UniqueConstraint("familia_id", "tipo", "nome", name="uq_categoria_familia_tipo_nome"),
    )
    id = database.Column(database.Integer, primary_key=True)
    familia_id = database.Column(database.Integer, database.ForeignKey("familia.id", ondelete="CASCADE"),
                                 nullable=False, index=True)
    nome = database.Column(database.String(60), nullable=False)
    tipo = database.Column(database.String(10), nullable=False)               # receita | despesa | tarefa
    cor = database.Column(database.String(7), nullable=False, default="#bf9b30")
    icone = database.Column(database.String(8), nullable=False, default="💰")
    ativa = database.Column(database.Boolean, nullable=False, default=True)
    meta_mensal = database.Column(DINHEIRO, nullable=True)                    # limite de gasto (só despesas)

    familia = database.relationship("Familia", back_populates="categorias")


class Receita(database.Model):
    """Entrada financeira realizada."""
    __table_args__ = (database.Index("ix_receita_familia_data", "familia_id", "data_recebimento"),)
    id = database.Column(database.Integer, primary_key=True)
    familia_id = database.Column(database.Integer, database.ForeignKey("familia.id", ondelete="CASCADE"), nullable=False)
    categoria_id = database.Column(database.Integer, database.ForeignKey("categoria.id"), nullable=False, index=True)
    usuario_id = database.Column(database.Integer, database.ForeignKey("usuario.id", ondelete="SET NULL"))
    conta_receber_id = database.Column(database.Integer,
                                       database.ForeignKey("conta_receber.id", ondelete="SET NULL"), unique=True)
    descricao = database.Column(database.String(160), nullable=False)
    valor = database.Column(DINHEIRO, nullable=False)
    data_recebimento = database.Column(database.Date, nullable=False, default=data_hoje)
    conta_origem = database.Column(database.String(80))
    observacoes = database.Column(database.Text)
    criado_em = database.Column(database.DateTime(timezone=True), nullable=False, default=agora)

    categoria = database.relationship("Categoria")
    usuario = database.relationship("Usuario")
    conta_receber = database.relationship("ContaReceber", back_populates="receita")


class Despesa(database.Model):
    """Saída financeira realizada (paga)."""
    __table_args__ = (database.Index("ix_despesa_familia_data", "familia_id", "data_pagamento"),)
    id = database.Column(database.Integer, primary_key=True)
    familia_id = database.Column(database.Integer, database.ForeignKey("familia.id", ondelete="CASCADE"), nullable=False)
    categoria_id = database.Column(database.Integer, database.ForeignKey("categoria.id"), nullable=False, index=True)
    usuario_id = database.Column(database.Integer, database.ForeignKey("usuario.id", ondelete="SET NULL"))
    conta_pagar_id = database.Column(database.Integer,
                                     database.ForeignKey("conta_pagar.id", ondelete="SET NULL"), unique=True)
    descricao = database.Column(database.String(160), nullable=False)
    valor = database.Column(DINHEIRO, nullable=False)
    data_pagamento = database.Column(database.Date, nullable=False, default=data_hoje)
    forma_pagamento = database.Column(database.String(30), nullable=False, default="Pix")
    observacoes = database.Column(database.Text)
    criado_em = database.Column(database.DateTime(timezone=True), nullable=False, default=agora)
    # Compra parcelada no cartão: cada parcela é uma Despesa no seu mês, ligadas pelo parcelamento_id
    parcelamento_id = database.Column(database.String(32), index=True)
    parcela_atual = database.Column(database.SmallInteger)
    total_parcelas = database.Column(database.SmallInteger)
    valor_total = database.Column(DINHEIRO)                      # valor total da compra

    categoria = database.relationship("Categoria")
    usuario = database.relationship("Usuario")
    conta_pagar = database.relationship("ContaPagar", back_populates="despesa")

    @property
    def descricao_completa(self):
        """Descrição com o número da parcela, ex.: "Geladeira (3/10)"."""
        return f"{self.descricao} ({self.parcela_atual}/{self.total_parcelas})" if self.total_parcelas else self.descricao

    @property
    def futura(self):
        return self.data_pagamento > data_hoje()


class ContaPagar(database.Model):
    """Obrigação futura: boleto, fatura, parcela, tributo, conta mensal..."""
    STATUS = ("Pendente", "Pago", "Atrasado", "Cancelado")
    __table_args__ = (
        database.Index("ix_conta_pagar_familia_venc", "familia_id", "data_vencimento"),
        database.Index("ix_conta_pagar_familia_status", "familia_id", "status"),
    )
    id = database.Column(database.Integer, primary_key=True)
    familia_id = database.Column(database.Integer, database.ForeignKey("familia.id", ondelete="CASCADE"), nullable=False)
    categoria_id = database.Column(database.Integer, database.ForeignKey("categoria.id"), nullable=False)
    descricao = database.Column(database.String(160), nullable=False)
    valor = database.Column(DINHEIRO, nullable=False)
    data_competencia = database.Column(database.Date)            # mês de referência da obrigação
    data_vencimento = database.Column(database.Date, nullable=False)
    status = database.Column(database.String(10), nullable=False, default="Pendente")
    recorrente = database.Column(database.Boolean, nullable=False, default=False)  # gera a do mês seguinte ao pagar
    parcela_atual = database.Column(database.SmallInteger)
    total_parcelas = database.Column(database.SmallInteger)
    data_pagamento = database.Column(database.Date)
    observacoes = database.Column(database.Text)
    criado_em = database.Column(database.DateTime(timezone=True), nullable=False, default=agora)

    categoria = database.relationship("Categoria")
    despesa = database.relationship("Despesa", back_populates="conta_pagar", uselist=False)

    @property
    def dias_para_vencer(self):
        return (self.data_vencimento - data_hoje()).days

    @property
    def aberta(self):
        return self.status in ("Pendente", "Atrasado")


class ContaReceber(database.Model):
    """Valor futuro previsto: serviço autônomo, reembolso, acordo, causa judicial, herança..."""
    STATUS = ("Previsto", "Recebido", "Em Atraso", "Cancelado")
    __table_args__ = (
        database.Index("ix_conta_receber_familia_prev", "familia_id", "data_prevista"),
        database.Index("ix_conta_receber_familia_status", "familia_id", "status"),
    )
    id = database.Column(database.Integer, primary_key=True)
    familia_id = database.Column(database.Integer, database.ForeignKey("familia.id", ondelete="CASCADE"), nullable=False)
    categoria_id = database.Column(database.Integer, database.ForeignKey("categoria.id"), nullable=False)
    descricao = database.Column(database.String(160), nullable=False)
    devedor = database.Column(database.String(120))               # quem deve pagar
    valor = database.Column(DINHEIRO, nullable=False)
    data_prevista = database.Column(database.Date, nullable=False)
    status = database.Column(database.String(10), nullable=False, default="Previsto")
    data_recebimento = database.Column(database.Date)
    documento = database.Column(database.String(120))             # nº de processo, contrato, recibo...
    observacoes = database.Column(database.Text)
    criado_em = database.Column(database.DateTime(timezone=True), nullable=False, default=agora)

    categoria = database.relationship("Categoria")
    receita = database.relationship("Receita", back_populates="conta_receber", uselist=False)

    @property
    def dias_para_vencer(self):
        return (self.data_prevista - data_hoje()).days

    @property
    def aberta(self):
        return self.status in ("Previsto", "Em Atraso")


# =============================================================== AGENDA DE TAREFAS
# Tipos de tarefa, status das ocorrências e prioridades ficam centralizados aqui:
# rótulos, ícones e cores vêm SEMPRE destes dicts (templates, gráficos e PDF).
TIPOS_TAREFA = {
    "diaria": {"rotulo": "Diária", "icone": "☀️", "cor": "#5B2E86"},
    "semanal": {"rotulo": "Semanal", "icone": "📅", "cor": "#0D6EFD"},
    "pontual": {"rotulo": "Pontual", "icone": "📌", "cor": "#E07A2F"},
}
STATUS_OCORRENCIA = {
    "pendente": {"rotulo": "Pendente", "cor": "#B48CD9"},
    "feita": {"rotulo": "Feita", "cor": "#198754"},
    "adiada": {"rotulo": "Adiada", "cor": "#FFC107"},
    "pulada": {"rotulo": "Pulada", "cor": "#8A8A8A"},
}
PRIORIDADES = {1: "Baixa", 2: "Normal", 3: "Alta"}
DIAS_SEMANA = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]   # índice = date.weekday()


class Tarefa(database.Model):
    """
    Regra de uma tarefa. Cada dia em que ela acontece vira uma Ocorrencia.

    - diaria:  todo dia a partir de `data` (até `data_fim`, se houver);
    - semanal: nos `dias_semana` ("0,2,4" = seg, qua, sex) a partir de `data`;
    - pontual: uma única vez, em `data`.
    """
    __table_args__ = (database.Index("ix_tarefa_familia_ativa", "familia_id", "ativa"),)
    id = database.Column(database.Integer, primary_key=True)
    familia_id = database.Column(database.Integer, database.ForeignKey("familia.id", ondelete="CASCADE"), nullable=False)
    categoria_id = database.Column(database.Integer, database.ForeignKey("categoria.id", ondelete="SET NULL"))
    responsavel_id = database.Column(database.Integer, database.ForeignKey("usuario.id", ondelete="SET NULL"))
    titulo = database.Column(database.String(120), nullable=False)
    descricao = database.Column(database.Text)
    tipo = database.Column(database.String(10), nullable=False, default="pontual")
    dias_semana = database.Column(database.String(20))            # só para semanal
    data = database.Column(database.Date, nullable=False, default=data_hoje)   # dia (pontual) ou início
    data_fim = database.Column(database.Date)                     # fim opcional das recorrentes
    horario = database.Column(database.Time)
    prioridade = database.Column(database.SmallInteger, nullable=False, default=2)
    ativa = database.Column(database.Boolean, nullable=False, default=True)
    criado_em = database.Column(database.DateTime(timezone=True), nullable=False, default=agora)

    categoria = database.relationship("Categoria")
    responsavel = database.relationship("Usuario")
    ocorrencias = database.relationship("Ocorrencia", back_populates="tarefa", cascade="all, delete-orphan",
                                        passive_deletes=True, lazy="dynamic")

    @property
    def dias(self):
        """Dias da semana como lista de inteiros (0 = segunda)."""
        return [int(d) for d in (self.dias_semana or "").split(",") if d.strip().isdigit()]

    @dias.setter
    def dias(self, valores):
        self.dias_semana = ",".join(str(d) for d in sorted({int(v) for v in valores})) or None

    @property
    def info_tipo(self):
        return TIPOS_TAREFA.get(self.tipo, TIPOS_TAREFA["pontual"])

    @property
    def descricao_recorrencia(self):
        if self.tipo == "diaria":
            return "Todos os dias"
        if self.tipo == "semanal":
            dias = self.dias
            if dias == [0, 1, 2, 3, 4]:
                return "Dias úteis"
            if dias == [5, 6]:
                return "Fins de semana"
            return ", ".join(DIAS_SEMANA[d] for d in dias) or "Sem dias definidos"
        return self.data.strftime("%d/%m/%Y")


class Ocorrencia(database.Model):
    """Uma tarefa num dia específico, com o seu status (pendente, feita, adiada, pulada)."""
    __table_args__ = (
        database.UniqueConstraint("tarefa_id", "data", name="uq_ocorrencia_tarefa_data"),
        database.Index("ix_ocorrencia_familia_data", "familia_id", "data"),
    )
    id = database.Column(database.Integer, primary_key=True)
    familia_id = database.Column(database.Integer, database.ForeignKey("familia.id", ondelete="CASCADE"), nullable=False)
    tarefa_id = database.Column(database.Integer, database.ForeignKey("tarefa.id", ondelete="CASCADE"), nullable=False)
    data = database.Column(database.Date, nullable=False)
    status = database.Column(database.String(10), nullable=False, default="pendente")
    concluida_em = database.Column(database.DateTime(timezone=True))
    concluida_por_id = database.Column(database.Integer, database.ForeignKey("usuario.id", ondelete="SET NULL"))

    tarefa = database.relationship("Tarefa", back_populates="ocorrencias")
    concluida_por = database.relationship("Usuario")

    @property
    def info_status(self):
        return STATUS_OCORRENCIA.get(self.status, STATUS_OCORRENCIA["pendente"])

    @property
    def feita(self):
        return self.status == "feita"

    @property
    def atrasada(self):
        """Só tarefas pontuais acumulam atraso; recorrentes perdidas não viram pilha de pendências."""
        return self.status == "pendente" and self.data < data_hoje() and self.tarefa.tipo == "pontual"
