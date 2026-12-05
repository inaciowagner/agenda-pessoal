"""
Configuração dos testes: banco SQLite temporário, isolado do PostgreSQL de
desenvolvimento. As variáveis de ambiente são definidas ANTES de importar o
app (o load_dotenv do app não sobrescreve variáveis já existentes).
"""

import os
import tempfile

_ARQUIVO_BANCO = os.path.join(tempfile.mkdtemp(prefix="agenda-testes-"), "teste.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_ARQUIVO_BANCO}"
os.environ["SECRET_KEY"] = "chave-de-teste"

import pytest  # noqa: E402

from app import app as flask_app, bcrypt, database  # noqa: E402
from app.models import Familia, Usuario  # noqa: E402

SENHA = "senha12345"


@pytest.fixture()
def app():
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with flask_app.app_context():
        database.drop_all()
        database.create_all()
        yield flask_app
        database.session.remove()


def criar_familia(nome="Família Teste", email="ana@teste.com"):
    familia = Familia(nome=nome)
    usuario = Usuario(familia=familia, nome="Ana Teste", email=email, papel="admin",
                      senha=bcrypt.generate_password_hash(SENHA).decode("utf-8"))
    database.session.add_all([familia, usuario])
    database.session.commit()
    return familia, usuario


@pytest.fixture()
def familia(app):
    return criar_familia()


@pytest.fixture()
def cliente(app, familia):
    """Cliente HTTP já logado como admin da família de teste."""
    c = app.test_client()
    c.post("/login", data={"email": familia[1].email, "senha": SENHA})
    return c
