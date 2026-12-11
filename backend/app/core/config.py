from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración leída de variables de entorno o del fichero .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Electromecánica Luis API"
    database_url: str = "postgresql+psycopg://taller:taller@localhost:5432/taller"
    cors_origins: list[str] = ["http://localhost:8080"]


settings = Settings()
