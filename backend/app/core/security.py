import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings

_ph = PasswordHasher()
# Hash fictício para igualar o tempo de resposta quando o e-mail não existe
_HASH_FALSO = _ph.hash("senha-falsa-para-timing")


def hash_senha(senha: str) -> str:
    return _ph.hash(senha)


gerar_hash_senha = hash_senha


def verificar_senha(primeiro: str | None, segundo: str | None = None) -> bool:
    """Aceita tanto (senha, hash_armazenado) quanto (hash_armazenado, senha)."""
    if primeiro and str(primeiro).startswith("$argon2"):
        hash_armazenado = primeiro
        senha = segundo or ""
    else:
        senha = primeiro or ""
        hash_armazenado = segundo
    try:
        return _ph.verify(hash_armazenado or _HASH_FALSO, senha) and bool(hash_armazenado)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def precisa_rehash(hash_armazenado: str) -> bool:
    try:
        return _ph.check_needs_rehash(hash_armazenado)
    except Exception:
        return False


def agora() -> datetime:
    return datetime.now(timezone.utc)


def criar_access_token(usuario_id: uuid.UUID) -> str:
    s = get_settings()
    payload = {
        "sub": str(usuario_id),
        "type": "access",
        "iat": agora(),
        "exp": agora() + timedelta(minutes=s.access_token_minutos),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def decodificar_access_token(token: str) -> uuid.UUID | None:
    s = get_settings()
    try:
        dados = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
        if dados.get("type") != "access":
            return None
        return uuid.UUID(dados["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        return None


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


hash_token_opaco = hash_token


def gerar_token_opaco() -> tuple[str, str]:
    """Retorna (token_em_claro, hash_sha256). Só o hash é guardado no banco."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)
