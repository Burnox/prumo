"""Limitador simples em memória (janela deslizante) por IP.

Suficiente para 1 processo. Ao escalar para várias instâncias, trocar por Redis.
"""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

_acessos: dict[str, deque[float]] = defaultdict(deque)


def _extrair_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for")
    if xff:
        primeiro = xff.split(",")[0].strip()
        if primeiro:
            return primeiro
    return request.client.host if request.client else "desconhecido"


def limitar(nome: str, maximo: int, janela_segundos: int):
    async def dependencia(request: Request) -> None:
        ip = _extrair_ip(request)
        chave = f"{nome}:{ip}"
        agora = time.monotonic()
        fila = _acessos[chave]
        while fila and agora - fila[0] > janela_segundos:
            fila.popleft()
        if len(fila) >= maximo:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Muitas tentativas. Aguarde alguns minutos e tente novamente.",
            )
        fila.append(agora)

    return dependencia


limiter_login = limitar("login", maximo=15, janela_segundos=60)
limiter_registro = limitar("registro", maximo=10, janela_segundos=300)
limiter_reset = limitar("reset", maximo=10, janela_segundos=300)
