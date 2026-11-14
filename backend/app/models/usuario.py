import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class TipoTokenConta(str, enum.Enum):
    VERIFICAR_EMAIL = "VERIFICAR_EMAIL"
    RESET_SENHA = "RESET_SENHA"


class StatusAssinatura(str, enum.Enum):
    ATIVA = "ATIVA"
    CANCELADA = "CANCELADA"
    EXPIRADA = "EXPIRADA"


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    # Anulável: contas criadas por login social (futuro) não têm senha
    senha_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_verificado: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    perfil: Mapped[Optional["Perfil"]] = relationship(
        "Perfil", back_populates="usuario", uselist=False, lazy="joined", cascade="all, delete-orphan"
    )
    assinaturas: Mapped[list["Assinatura"]] = relationship(
        "Assinatura", cascade="all, delete-orphan"
    )


class Perfil(Base):
    __tablename__ = "perfis"

    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True
    )
    nome_exibicao: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    telefone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    data_nascimento: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    moeda: Mapped[str] = mapped_column(String(3), default="BRL", nullable=False)
    fuso: Mapped[str] = mapped_column(String(50), default="America/Sao_Paulo", nullable=False)
    onboarding_concluido: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    usuario: Mapped["Usuario"] = relationship("Usuario", back_populates="perfil")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("usuarios.id", ondelete="CASCADE"), index=True, nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revogado_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TokenConta(Base):
    """Tokens de uso único: verificação de e-mail e redefinição de senha."""

    __tablename__ = "tokens_conta"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("usuarios.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tipo: Mapped[TipoTokenConta] = mapped_column(
        Enum(TipoTokenConta, native_enum=False, length=20), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    usado_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Plano(Base):
    __tablename__ = "planos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    nome: Mapped[str] = mapped_column(String(60), nullable=False)
    preco_mensal: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    # Ex.: {"max_cartoes": 1, "max_importacoes_mes": 5, "simulador_amortizacao": false}
    # Valor null/ausente = ilimitado
    limites: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)


class Assinatura(Base):
    __tablename__ = "assinaturas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("usuarios.id", ondelete="CASCADE"), index=True, nullable=False
    )
    plano_id: Mapped[int] = mapped_column(ForeignKey("planos.id"), nullable=False)
    status: Mapped[StatusAssinatura] = mapped_column(
        Enum(StatusAssinatura, native_enum=False, length=20),
        default=StatusAssinatura.ATIVA,
        nullable=False,
    )
    inicio: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    fim: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    provedor_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    plano: Mapped["Plano"] = relationship("Plano", lazy="joined")
