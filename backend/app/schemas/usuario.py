import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegistroRequest(BaseModel):
    nome: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    senha: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    senha: str = Field(..., min_length=1, max_length=128)


class VerificarEmailRequest(BaseModel):
    token: str = Field(..., min_length=10)


class ReenviarVerificacaoRequest(BaseModel):
    email: EmailStr


class EsqueciSenhaRequest(BaseModel):
    email: EmailStr


class ResetarSenhaRequest(BaseModel):
    token: str = Field(..., min_length=10)
    nova_senha: str = Field(..., min_length=8, max_length=128)


class AlterarSenhaRequest(BaseModel):
    senha_atual: str = Field(..., min_length=1)
    nova_senha: str = Field(..., min_length=8, max_length=128)


class ExcluirContaRequest(BaseModel):
    senha: str = Field(..., min_length=1)


class PerfilRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    nome_exibicao: Optional[str] = None
    telefone: Optional[str] = None
    data_nascimento: Optional[date] = None
    moeda: str = "BRL"
    fuso: str = "America/Sao_Paulo"
    onboarding_concluido: bool = False


class PerfilUpdate(BaseModel):
    nome: Optional[str] = Field(default=None, min_length=2, max_length=120)
    nome_exibicao: Optional[str] = Field(default=None, max_length=80)
    telefone: Optional[str] = Field(default=None, max_length=30)
    data_nascimento: Optional[date] = None
    moeda: Optional[str] = Field(default=None, max_length=3)
    fuso: Optional[str] = Field(default=None, max_length=50)
    onboarding_concluido: Optional[bool] = None


class PlanoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo: str
    nome: str
    preco_mensal: Decimal
    limites: dict[str, Any]


class AssinaturaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    inicio: datetime
    fim: Optional[datetime] = None
    plano: PlanoRead


class TrocarPlanoRequest(BaseModel):
    codigo_plano: str = Field(..., description="FREE ou PRO")


class UsuarioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    nome: str
    ativo: bool
    email_verificado: bool
    criado_em: datetime
    perfil: Optional[PerfilRead] = None
    plano_atual: Optional[PlanoRead] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioRead


class MensagemResponse(BaseModel):
    mensagem: str
    token_dev: Optional[str] = Field(
        default=None,
        description="Em ambiente de desenvolvimento, retorna o token para facilitar testes rápidos além do Mailpit",
    )
