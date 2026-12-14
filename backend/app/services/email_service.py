import asyncio
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def _enviar_smtp_sincrono(destinatario: str, assunto: str, corpo_texto: str, corpo_html: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = settings.email_from
    msg["To"] = destinatario
    msg.set_content(corpo_texto)
    msg.add_alternative(corpo_html, subtype="html")

    if not settings.smtp_host or (settings.vercel and settings.smtp_host == "localhost"):
        logger.info("[EMAIL LOG] Para=%s | Assunto=%s\n%s", destinatario, assunto, corpo_texto)
        return

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
        if settings.smtp_tls:
            server.starttls()
        if settings.smtp_user and settings.smtp_password:
            server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(msg)


async def enviar_email_verificacao(email: str, nome: str, token: str) -> None:
    link = f"{settings.frontend_url_efetiva}/?acao=verificar-email&token={token}"
    assunto = "Prumo — Confirme seu endereço de e-mail"
    texto = (
        f"Olá, {nome}!\n\n"
        f"Bem-vindo ao Prumo. Para ativar sua conta, confirme seu e-mail pelo link abaixo:\n"
        f"{link}\n\n"
        f"Ou copie o código de verificação: {token}\n\n"
        f"Este código expira em {settings.email_token_horas} horas."
    )
    html = f"""
    <div style="font-family: sans-serif; max-width: 520px; margin: 0 auto; padding: 24px; background: #0f172a; color: #f8fafc; border-radius: 12px;">
      <h2 style="color: #10b981; margin-top: 0;">Prumo — Gestão Financeira</h2>
      <p>Olá, <strong>{nome}</strong>!</p>
      <p>Para ativar sua conta no Prumo, clique no botão abaixo ou utilize o código de verificação na tela de login:</p>
      <p style="margin: 24px 0;">
        <a href="{link}" style="background: #10b981; color: #052e16; font-weight: 700; text-decoration: none; padding: 12px 20px; border-radius: 8px; display: inline-block;">
          Confirmar meu e-mail
        </a>
      </p>
      <p style="font-size: 13px; color: #94a3b8;">Código de verificação manual:</p>
      <code style="display: block; padding: 10px; background: #1e293b; color: #38bdf8; border-radius: 6px; word-break: break-all;">{token}</code>
    </div>
    """
    try:
        await asyncio.to_thread(_enviar_smtp_sincrono, email, assunto, texto, html)
    except Exception as exc:
        logger.warning("Falha ao enviar e-mail SMTP (%s). Link de verificação: %s", exc, link)


async def enviar_email_reset_senha(email: str, nome: str, token: str) -> None:
    link = f"{settings.frontend_url_efetiva}/?acao=resetar-senha&token={token}"
    assunto = "Prumo — Redefinição de senha"
    texto = (
        f"Olá, {nome}!\n\n"
        f"Recebemos uma solicitação para redefinir sua senha no Prumo.\n"
        f"Acesse o link abaixo (válido por {settings.reset_token_minutos} minutos):\n"
        f"{link}\n\n"
        f"Código de redefinição: {token}\n\n"
        f"Se você não solicitou, ignore este e-mail."
    )
    html = f"""
    <div style="font-family: sans-serif; max-width: 520px; margin: 0 auto; padding: 24px; background: #0f172a; color: #f8fafc; border-radius: 12px;">
      <h2 style="color: #10b981; margin-top: 0;">Prumo — Redefinir Senha</h2>
      <p>Olá, <strong>{nome}</strong>!</p>
      <p>Use o botão ou o código abaixo para definir uma nova senha (válido por {settings.reset_token_minutos} minutos):</p>
      <p style="margin: 24px 0;">
        <a href="{link}" style="background: #3b82f6; color: #ffffff; font-weight: 700; text-decoration: none; padding: 12px 20px; border-radius: 8px; display: inline-block;">
          Redefinir minha senha
        </a>
      </p>
      <code style="display: block; padding: 10px; background: #1e293b; color: #38bdf8; border-radius: 6px; word-break: break-all;">{token}</code>
    </div>
    """
    try:
        await asyncio.to_thread(_enviar_smtp_sincrono, email, assunto, texto, html)
    except Exception as exc:
        logger.warning("Falha ao enviar e-mail de reset SMTP (%s). Link: %s", exc, link)
