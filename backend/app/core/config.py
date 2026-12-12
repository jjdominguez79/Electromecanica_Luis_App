from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración leída de variables de entorno o del fichero .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Electromecánica Luis API"
    database_url: str = "postgresql+psycopg://taller:taller@localhost:5432/taller"
    cors_origins: list[str] = ["http://localhost:8080"]

    # Autenticación. En producción SECRET_KEY debe ser una cadena larga y aleatoria.
    secret_key: str = "cambiar-en-produccion-esta-clave-no-es-segura"
    token_minutos: int = 60 * 12  # una jornada de trabajo

    # Envío automático a la AEAT de los registros Verifactu pendientes (hilo en segundo plano)
    verifactu_envio_automatico: bool = True


settings = Settings()
