"""
Formulários e validações (Flask-WTF / WTForms).

- Todos herdam de FlaskForm -> token CSRF automático.
- Os validadores (DataRequired, NumberRange, Length...) também geram os
  atributos HTML5 (required, min, maxlength), validando no navegador e no servidor.
- As opções de categoria são carregadas na rota (dependem da família logada).
"""

from decimal import Decimal

from flask_wtf import FlaskForm
from wtforms import (BooleanField, DateField, DecimalField, EmailField, IntegerField, PasswordField,
                     SelectField, SelectMultipleField, StringField, SubmitField, TextAreaField, TimeField)
from wtforms.widgets import CheckboxInput, ListWidget
from wtforms.validators import (DataRequired, Email, EqualTo, Length, NumberRange, Optional, Regexp,
                                ValidationError)

from app import data_hoje
from app.models import DIAS_SEMANA, PRIORIDADES, TIPOS_TAREFA, Usuario


class FormBase(FlaskForm):
    """Base de todos os formulários: mensagens padrão do WTForms em português."""
    class Meta:
        locales = ["pt_BR", "pt"]

CARTAO_PARCELADO = "Cartão de crédito parcelado"
FORMAS_PAGAMENTO = ["Pix", "Dinheiro", "Cartão de débito", "Cartão de crédito", CARTAO_PARCELADO, "Boleto",
                    "Transferência", "Débito automático"]
# Na baixa de uma conta a pagar não existe parcelamento (a conta já é uma parcela)
FORMAS_PAGAMENTO_BAIXA = [f for f in FORMAS_PAGAMENTO if f != CARTAO_PARCELADO]
MOEDAS = [("BRL", "Real (R$)"), ("USD", "Dólar (US$)"), ("EUR", "Euro (€)")]
ICONES = ["💰", "💼", "🎓", "👪", "📈", "🧾", "🔁", "⚖️", "🏠", "🛒", "🚗", "🩺", "📚", "🎉", "📌",
          "🔀", "💡", "📱", "🐾", "👕", "✈️", "🎁", "🏛️", "💳",
          "💊", "🧹", "🧺", "🗑️", "🍽️", "🏃", "🧘", "📞", "🛏️", "🌱", "🐶", "✅"]

valor_validadores = [DataRequired("Informe o valor."),
                     NumberRange(min=Decimal("0.01"), max=Decimal("9999999999.99"), message="Valor inválido.")]


def campo_valor(rotulo="Valor"):
    return DecimalField(rotulo, places=2, validators=valor_validadores,
                        render_kw={"step": "0.01", "min": "0.01", "inputmode": "decimal"})


# ------------------------------------------------------------------ autenticação
class FormLogin(FormBase):
    email = EmailField("E-mail", validators=[DataRequired(), Email("E-mail inválido.")])
    senha = PasswordField("Senha", validators=[DataRequired()])
    lembrar = BooleanField("Manter conectado")
    botao = SubmitField("Entrar")


class FormCriarConta(FormBase):
    nome_familia = StringField("Nome da família", validators=[DataRequired(), Length(2, 120)],
                               render_kw={"placeholder": "Ex.: Família Silva"})
    nome = StringField("Seu nome", validators=[DataRequired(), Length(2, 120)])
    email = EmailField("E-mail", validators=[DataRequired(), Email("E-mail inválido."), Length(max=160)])
    senha = PasswordField("Senha", validators=[DataRequired(), Length(8, 72, "A senha deve ter de 8 a 72 caracteres.")])
    confirm_senha = PasswordField("Confirme a senha", validators=[DataRequired(), EqualTo("senha", "As senhas não conferem.")])
    botao = SubmitField("Criar conta")

    def validate_email(self, email):
        if Usuario.query.filter_by(email=email.data.lower().strip()).first():
            raise ValidationError("E-mail já cadastrado, faça login para continuar.")


# ------------------------------------------------------------------ lançamentos
class FormReceita(FormBase):
    descricao = StringField("Descrição", validators=[DataRequired(), Length(max=160)])
    valor = campo_valor()
    data_recebimento = DateField("Data de recebimento", default=data_hoje, validators=[DataRequired()])
    categoria_id = SelectField("Categoria", coerce=int, validators=[DataRequired("Escolha a categoria.")])
    conta_origem = StringField("Conta / origem", validators=[Optional(), Length(max=80)],
                               render_kw={"placeholder": "Ex.: Conta corrente Banco X"})
    observacoes = TextAreaField("Observações", validators=[Optional(), Length(max=2000)])
    botao = SubmitField("Salvar receita")


class FormDespesa(FormBase):
    """
    Despesa à vista ou compra parcelada no cartão. No parcelado, `valor` é o
    valor da parcela; com dois dos três campos (total, parcela, nº de parcelas)
    a tela calcula o terceiro, e o servidor confere se batem.
    Na edição de uma despesa, a rota remove os campos de parcelamento.
    """
    descricao = StringField("Descrição", validators=[DataRequired(), Length(max=160)])
    forma_pagamento = SelectField("Forma de pagamento", choices=FORMAS_PAGAMENTO)
    valor_total = DecimalField("Valor total da compra", places=2,
                               validators=[Optional(), NumberRange(min=Decimal("0.02"), max=Decimal("9999999999.99"),
                                                                   message="Valor inválido.")],
                               render_kw={"step": "0.01", "min": "0.02", "inputmode": "decimal"})
    total_parcelas = IntegerField("Número de parcelas", validators=[Optional(), NumberRange(2, 48, "De 2 a 48 parcelas.")],
                                  render_kw={"min": 2, "max": 48, "inputmode": "numeric"})
    valor = campo_valor()
    data_pagamento = DateField("Data do pagamento", default=data_hoje, validators=[DataRequired()])
    categoria_id = SelectField("Categoria", coerce=int, validators=[DataRequired("Escolha a categoria.")])
    observacoes = TextAreaField("Observações", validators=[Optional(), Length(max=2000)])
    botao = SubmitField("Salvar despesa")

    @property
    def parcelado(self):
        # `del form.campo` deixa o atributo como None, por isso a checagem é em _fields
        return self.forma_pagamento.data == CARTAO_PARCELADO and "total_parcelas" in self._fields

    def validate(self, extra_validators=None):
        if not super().validate(extra_validators):
            return False
        if not self.parcelado:
            return True
        n, total, parcela = self.total_parcelas.data, self.valor_total.data, self.valor.data
        if not n:
            self.total_parcelas.errors.append("Informe em quantas parcelas foi a compra.")
        if total is None:
            self.valor_total.errors.append("Informe o valor total da compra.")
        if not n or total is None:
            return False
        # tolerância de 1 centavo por parcela (arredondamento)
        if abs(parcela * n - total) > Decimal("0.01") * n:
            br = lambda v: f"{v:.2f}".replace(".", ",")  # noqa: E731
            self.valor.errors.append(
                f"{n} × {br(parcela)} = {br(parcela * n)}, mas o total informado é {br(total)}. "
                "Se houver juros, informe o total com os juros.")
            return False
        return True


class FormContaPagar(FormBase):
    descricao = StringField("Descrição", validators=[DataRequired(), Length(max=160)],
                            render_kw={"placeholder": "Ex.: Conta de luz, IPTU, parcela do carro"})
    valor = campo_valor()
    data_vencimento = DateField("Vencimento", validators=[DataRequired()])
    data_competencia = DateField("Competência (mês de referência)", validators=[Optional()])
    categoria_id = SelectField("Categoria", coerce=int, validators=[DataRequired("Escolha a categoria.")])
    recorrente = BooleanField("Conta mensal recorrente (gera a do mês seguinte ao pagar)")
    total_parcelas = IntegerField("Nº de parcelas (cria uma conta por parcela)", default=1,
                                  validators=[Optional(), NumberRange(1, 360)], render_kw={"min": 1, "max": 360})
    status = SelectField("Status", choices=["Pendente", "Cancelado"])
    observacoes = TextAreaField("Observações", validators=[Optional(), Length(max=2000)])
    botao = SubmitField("Salvar conta")


class FormContaReceber(FormBase):
    descricao = StringField("Descrição", validators=[DataRequired(), Length(max=160)],
                            render_kw={"placeholder": "Ex.: Serviço de consultoria, reembolso plano de saúde"})
    devedor = StringField("Pagador / devedor", validators=[Optional(), Length(max=120)])
    valor = campo_valor()
    data_prevista = DateField("Data esperada", validators=[DataRequired()])
    categoria_id = SelectField("Categoria", coerce=int, validators=[DataRequired("Escolha a categoria.")])
    documento = StringField("Documento de referência", validators=[Optional(), Length(max=120)],
                            render_kw={"placeholder": "Nº do processo, contrato, recibo..."})
    status = SelectField("Status", choices=["Previsto", "Cancelado"])
    observacoes = TextAreaField("Observações documentais", validators=[Optional(), Length(max=2000)])
    botao = SubmitField("Salvar")


class FormBaixaPagamento(FormBase):
    """Dar baixa numa conta a pagar -> gera a Despesa."""
    data_pagamento = DateField("Data efetiva do pagamento", default=data_hoje, validators=[DataRequired()])
    valor = campo_valor("Valor pago")
    forma_pagamento = SelectField("Forma de pagamento", choices=FORMAS_PAGAMENTO_BAIXA)
    botao = SubmitField("Confirmar pagamento")


class FormBaixaRecebimento(FormBase):
    """Confirmar recebimento de uma conta a receber -> gera a Receita."""
    data_recebimento = DateField("Data do recebimento", default=data_hoje, validators=[DataRequired()])
    valor = campo_valor("Valor recebido")
    conta_origem = StringField("Conta de destino", validators=[Optional(), Length(max=80)])
    botao = SubmitField("Confirmar recebimento")


# ------------------------------------------------------------------ filtros (GET, sem CSRF)
class FormFiltro(FormBase):
    class Meta:
        csrf = False

    data_inicio = DateField("De", validators=[Optional()])
    data_fim = DateField("Até", validators=[Optional()])
    categoria_id = SelectField("Categoria", coerce=int, validators=[Optional()])
    forma_pagamento = SelectField("Forma de pagamento", choices=[("", "Todas")] + [(f, f) for f in FORMAS_PAGAMENTO],
                                  validators=[Optional()])
    valor_min = DecimalField("Valor mínimo", validators=[Optional()], render_kw={"step": "0.01", "min": "0"})
    valor_max = DecimalField("Valor máximo", validators=[Optional()], render_kw={"step": "0.01", "min": "0"})
    status = SelectField("Status", choices=[("", "Todos")], validators=[Optional()])
    botao = SubmitField("Filtrar")


class FormRelatorio(FormBase):
    class Meta:
        csrf = False

    conteudo = SelectField("Conteúdo", choices=[("tudo", "Tarefas e finanças"), ("tarefas", "Só tarefas"),
                                                ("financas", "Só finanças")], default="tudo")
    data_inicio = DateField("De", validators=[Optional()])
    data_fim = DateField("Até", validators=[Optional()])
    tipo = SelectField("Movimentação", choices=[("todos", "Receitas e despesas"), ("receita", "Somente receitas"),
                                                ("despesa", "Somente despesas")], default="todos")
    categoria_id = SelectField("Categoria", coerce=int, validators=[Optional()])
    status = SelectField("Status das contas", choices=[("", "Todos"), ("Pendente", "Pendente"), ("Pago", "Pago"),
                                                       ("Atrasado", "Atrasado"), ("Previsto", "Previsto"),
                                                       ("Recebido", "Recebido"), ("Em Atraso", "Em Atraso"),
                                                       ("Cancelado", "Cancelado")], validators=[Optional()])
    ano = IntegerField("Ano do balanço", validators=[Optional(), NumberRange(2000, 2100)])
    botao = SubmitField("Gerar relatório")


# ------------------------------------------------------------------ configurações
class FormPreferencias(FormBase):
    nome = StringField("Nome da família", validators=[DataRequired(), Length(2, 120)])
    moeda = SelectField("Moeda", choices=MOEDAS)
    dia_fechamento = IntegerField("Dia de fechamento do mês", validators=[DataRequired(), NumberRange(1, 28)],
                                  render_kw={"min": 1, "max": 28})
    dias_alerta = IntegerField("Alertar vencimentos com quantos dias de antecedência",
                               validators=[DataRequired(), NumberRange(0, 60)], render_kw={"min": 0, "max": 60})
    botao = SubmitField("Salvar preferências")


class FormCategoria(FormBase):
    nome = StringField("Nome", validators=[DataRequired(), Length(max=60)])
    tipo = SelectField("Tipo", choices=[("despesa", "Despesa"), ("receita", "Receita"), ("tarefa", "Tarefa")])
    cor = StringField("Cor", default="#bf9b30",
                      validators=[DataRequired(), Regexp(r"^#[0-9a-fA-F]{6}$", message="Cor inválida.")],
                      render_kw={"type": "color"})
    icone = SelectField("Ícone", choices=[(i, i) for i in ICONES])
    ativa = BooleanField("Ativa", default=True)
    meta_mensal = DecimalField("Meta mensal de gasto (opcional, só despesas)", places=2,
                               validators=[Optional(), NumberRange(min=0)], render_kw={"step": "0.01", "min": "0"})
    botao = SubmitField("Salvar categoria")


class FormPerfil(FormBase):
    nome = StringField("Nome", validators=[DataRequired(), Length(2, 120)])
    email = EmailField("E-mail", validators=[DataRequired(), Email("E-mail inválido."), Length(max=160)])
    botao = SubmitField("Salvar perfil")


class FormSenha(FormBase):
    senha_atual = PasswordField("Senha atual", validators=[DataRequired()])
    nova_senha = PasswordField("Nova senha", validators=[DataRequired(), Length(8, 72, "A senha deve ter de 8 a 72 caracteres.")])
    confirm_senha = PasswordField("Confirme a nova senha",
                                  validators=[DataRequired(), EqualTo("nova_senha", "As senhas não conferem.")])
    botao_senha = SubmitField("Alterar senha")


class FormMembro(FormBase):
    nome = StringField("Nome", validators=[DataRequired(), Length(2, 120)])
    email = EmailField("E-mail", validators=[DataRequired(), Email("E-mail inválido."), Length(max=160)])
    senha = PasswordField("Senha inicial", validators=[DataRequired(), Length(8, 72, "A senha deve ter de 8 a 72 caracteres.")])
    papel = SelectField("Papel", choices=[("membro", "Membro"), ("admin", "Administrador")])
    botao = SubmitField("Adicionar membro")

    def validate_email(self, email):
        if Usuario.query.filter_by(email=email.data.lower().strip()).first():
            raise ValidationError("E-mail já cadastrado.")


# ------------------------------------------------------------------ agenda de tarefas
class CaixasDeSelecao(SelectMultipleField):
    """Lista de checkboxes (usada para os dias da semana)."""
    widget = ListWidget(prefix_label=False)
    option_widget = CheckboxInput()


class FormTarefa(FormBase):
    titulo = StringField("O que precisa ser feito?", validators=[DataRequired("Escreva a tarefa."), Length(max=120)],
                         render_kw={"placeholder": "Ex.: Tomar o remédio, levar o lixo, pagar a luz",
                                    "autofocus": True})
    tipo = SelectField("Repetição", choices=[(k, f"{v['icone']} {v['rotulo']}") for k, v in TIPOS_TAREFA.items()],
                       default="pontual")
    # Sem Optional(): ele interromperia a cadeia e o validate_dias abaixo não rodaria
    dias = CaixasDeSelecao("Dias da semana", coerce=int, choices=list(enumerate(DIAS_SEMANA)))
    data = DateField("Data (pontual) ou início (repetição)", default=data_hoje, validators=[DataRequired()])
    data_fim = DateField("Repetir até (opcional)", validators=[Optional()])
    horario = TimeField("Horário (opcional)", validators=[Optional()])
    prioridade = SelectField("Prioridade", coerce=int, choices=list(PRIORIDADES.items()), default=2)
    categoria_id = SelectField("Categoria", coerce=int, validators=[Optional()])
    responsavel_id = SelectField("Responsável", coerce=int, validators=[Optional()])
    descricao = TextAreaField("Detalhes / passo a passo (opcional)", validators=[Optional(), Length(max=2000)],
                              render_kw={"placeholder": "Dica: quebre em passos pequenos, um por linha."})
    ativa = BooleanField("Ativa", default=True)
    botao = SubmitField("Salvar tarefa")

    def validate_dias(self, campo):
        if self.tipo.data == "semanal" and not campo.data:
            raise ValidationError("Escolha pelo menos um dia da semana.")

    def validate_data_fim(self, campo):
        if campo.data and self.data.data and campo.data < self.data.data:
            raise ValidationError("A data final deve ser depois do início.")


class FormTarefaRapida(FormBase):
    """Captura rápida: só o título, vira tarefa pontual para hoje."""
    titulo = StringField("Nova tarefa para hoje", validators=[DataRequired("Escreva a tarefa."), Length(max=120)],
                         render_kw={"placeholder": "Anote antes de esquecer…", "autocomplete": "off"})
    botao = SubmitField("Adicionar")
