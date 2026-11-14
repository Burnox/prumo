from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    environment: str = "development"
    frontend_url: str = "http://localhost:4200"

    jwt_secret: str = "dev-insecure-troque-em-producao"
    jwt_algorithm: str = "HS256"
    access_token_minutos: int = 60
    refresh_token_dias: int = 14
    token_verificacao_horas: int = 24
    token_reset_senha_horas: int = 1

    # E-mail (Mailpit em desenvolvimento)
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = False
    email_from: str = "Prumo <nao-responda@prumo.local>"

    @property
    def producao(self) -> bool:
        return self.environment.lower() in {"production", "prod"}

    @property
    def cookie_secure(self) -> bool:
        return self.producao

    @property
    def smtp_tls(self) -> bool:
        return self.smtp_starttls

    @property
    def email_token_horas(self) -> int:
        return self.token_verificacao_horas

    @property
    def reset_token_minutos(self) -> int:
        return self.token_reset_senha_horas * 60


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.producao and s.jwt_secret.startswith("dev-insecure"):
        raise RuntimeError("Defina JWT_SECRET em produção.")
    return s


settings = get_settings()
