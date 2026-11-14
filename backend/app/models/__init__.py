# Importa todos os models para registrar as tabelas no metadata (Alembic/mappers)
from app.models import (  # noqa: F401
    cartao_credito,
    emprestimo,
    importacao,
    recorrente,
    renda,
    transacao,
    usuario,
)
