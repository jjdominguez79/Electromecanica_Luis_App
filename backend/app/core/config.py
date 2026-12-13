from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración leída de variables de entorno o del fichero .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Electromecánica Luis API"
    database_url: str
    cors_origins: list[str] = Field(default_factory=list)
    secret_key: str = Field(min_length=32, repr=False)
    api_docs: bool = True
    modo_local_sin_red: bool = False

    token_minutos: int = 60 * 12  # una jornada de trabajo

    # Envío automático a la AEAT de los registros Verifactu pendientes (hilo en segundo plano)
    verifactu_envio_automatico: bool = False

    @field_validator("secret_key")
    @classmethod
    def rechazar_clave_publica(cls, clave: str) -> str:
        if clave == "cambiar-en-produccion-esta-clave-no-es-segura" or len(clave.strip()) < 32:
            raise ValueError("Configura una SECRET_KEY aleatoria propia de esta instalación")
        return clave

    @field_validator("cors_origins")
    @classmethod
    def limitar_cors_local(cls, origenes: list[str]) -> list[str]:
        from urllib.parse import urlsplit

        for origen in origenes:
            url = urlsplit(origen)
            if (
                url.scheme not in ("http", "https")
                or url.hostname not in ("localhost", "127.0.0.1", "::1")
                or url.username is not None
                or url.path or url.query or url.fragment
                or not url.netloc
            ):
                raise ValueError("CORS solo admite orígenes locales explícitos")
            # Fuerza la validación del puerto y de la dirección completa.
            if origen != f"{url.scheme}://{url.netloc}" or url.port == 0:
                raise ValueError("El origen CORS no es válido")
        return origenes


settings = Settings()
