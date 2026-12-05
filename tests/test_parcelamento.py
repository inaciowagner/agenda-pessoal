"""Testes da compra parcelada no cartão de crédito."""

from datetime import date
from decimal import Decimal

from app import database
from app.models import Categoria, Despesa
from app.utils import calcular_parcelas, mesmo_dia_meses_depois

PARCELADO = "Cartão de crédito parcelado"


def _categoria(familia):
    cat = Categoria(familia_id=familia.id, nome="Casa", tipo="despesa")
    database.session.add(cat)
    database.session.commit()
    return cat


def _dados(cat, **extra):
    return {"descricao": "Geladeira", "forma_pagamento": PARCELADO, "categoria_id": str(cat.id),
            "data_pagamento": "2026-01-31", **extra}


# ------------------------------------------------------------------ cálculo (sem banco)
def test_parcelas_somam_exatamente_o_total_e_a_ultima_absorve_os_centavos():
    parcelas = calcular_parcelas(Decimal("100.00"), 3, date(2026, 1, 10))
    assert [v for _, _, v in parcelas] == [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")]
    assert sum(v for _, _, v in parcelas) == Decimal("100.00")
    assert [n for n, _, _ in parcelas] == [1, 2, 3]


def test_parcelas_caem_no_mesmo_dia_dos_meses_seguintes_respeitando_mes_curto():
    datas = [d for _, d, _ in calcular_parcelas(Decimal("400"), 4, date(2026, 11, 30))]
    assert datas == [date(2026, 11, 30), date(2026, 12, 30), date(2027, 1, 30), date(2027, 2, 28)]
    assert mesmo_dia_meses_depois(date(2028, 1, 31), 1) == date(2028, 2, 29)   # ano bissexto


# ------------------------------------------------------------------ rota
def test_compra_parcelada_cria_uma_despesa_por_mes(cliente, familia):
    cat = _categoria(familia[0])
    resposta = cliente.post("/despesas/nova", data=_dados(cat, valor_total="1500.00", total_parcelas="10", valor="150.00"))
    assert resposta.status_code == 302
    parcelas = Despesa.query.order_by(Despesa.parcela_atual).all()
    assert len(parcelas) == 10
    assert {p.parcelamento_id for p in parcelas} != {None} and len({p.parcelamento_id for p in parcelas}) == 1
    assert sum(p.valor for p in parcelas) == Decimal("1500.00")
    assert parcelas[1].data_pagamento == date(2026, 2, 28)       # 31/01 -> fevereiro termina dia 28
    assert parcelas[-1].data_pagamento == date(2026, 10, 31)
    assert parcelas[3].descricao_completa == "Geladeira (4/10)"
    assert all(p.valor_total == Decimal("1500.00") and p.forma_pagamento == PARCELADO for p in parcelas)


def test_parcela_que_nao_bate_com_o_total_e_recusada(cliente, familia):
    cat = _categoria(familia[0])
    resposta = cliente.post("/despesas/nova", data=_dados(cat, valor_total="1500.00", total_parcelas="10", valor="170.00"))
    html = resposta.get_data(as_text=True)
    assert resposta.status_code == 200 and "Se houver juros" in html and "1700,00" in html
    assert Despesa.query.count() == 0


def test_parcelado_exige_total_e_numero_de_parcelas(cliente, familia):
    cat = _categoria(familia[0])
    html = cliente.post("/despesas/nova", data=_dados(cat, valor="150.00")).get_data(as_text=True)
    assert "Informe em quantas parcelas" in html and "Informe o valor total" in html
    assert Despesa.query.count() == 0


def test_despesa_a_vista_continua_igual(cliente, familia):
    cat = _categoria(familia[0])
    cliente.post("/despesas/nova", data=_dados(cat, forma_pagamento="Pix", valor="80.00"))
    d = Despesa.query.one()
    assert (d.valor, d.total_parcelas, d.parcelamento_id) == (Decimal("80.00"), None, None)


def test_editar_altera_so_uma_parcela_e_excluir_compra_remove_todas(cliente, familia):
    cat = _categoria(familia[0])
    cliente.post("/despesas/nova", data=_dados(cat, valor_total="300.00", total_parcelas="3", valor="100.00"))
    segunda = Despesa.query.filter_by(parcela_atual=2).one()
    pagina = cliente.get(f"/despesas/{segunda.id}/editar").get_data(as_text=True)
    assert "Parcela 2 de 3" in pagina and 'name="total_parcelas"' not in pagina
    cliente.post(f"/despesas/{segunda.id}/editar", data={"descricao": "Geladeira", "forma_pagamento": PARCELADO,
                                                        "categoria_id": str(cat.id), "valor": "120.00",
                                                        "data_pagamento": "2026-02-28"})
    assert [d.valor for d in Despesa.query.order_by(Despesa.parcela_atual)] == [Decimal("100.00"), Decimal("120.00"),
                                                                                 Decimal("100.00")]
    resposta = cliente.post(f"/despesas/parcelamento/{segunda.parcelamento_id}/excluir")
    assert resposta.status_code == 302 and Despesa.query.count() == 0


def test_outra_familia_nao_exclui_parcelamento_alheio(cliente, app):
    from tests.conftest import criar_familia
    outra, usuario = criar_familia("Outra", "bob@teste.com")
    cat = _categoria(outra)
    database.session.add(Despesa(familia_id=outra.id, categoria_id=cat.id, descricao="TV", valor=Decimal("100"),
                                 data_pagamento=date(2026, 1, 1), parcelamento_id="abc", parcela_atual=1,
                                 total_parcelas=2, valor_total=Decimal("200")))
    database.session.commit()
    assert cliente.post("/despesas/parcelamento/abc/excluir").status_code == 404
    assert Despesa.query.count() == 1


def test_baixa_de_conta_nao_oferece_parcelado():
    from app.forms import FORMAS_PAGAMENTO_BAIXA
    assert PARCELADO not in FORMAS_PAGAMENTO_BAIXA
