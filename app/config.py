
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Utility Problem Reporting"

    debug: bool = False

    secret_key: str = "CHANGE_ME"

    database_url: str = "sqlite+aiosqlite:///./utility.db"

    access_token_expire_minutes: int = 1440

    # Telegram bot sozlamalari
    bot_token: str = ""

    admin_id: int = 0

    # Murojaatlar yuboriladigan Telegram guruh ID
    group_chat_id: int = -1005918798375

    bot_api_secret: str = "CHANGE_ME_BOT_SECRET"

    # Fayl yuklash sozlamalari
    upload_dir: str = "uploads"

    max_upload_mb: int = 8

    # Frontend manzili
    cors_origins: str = "http://127.0.0.1:8000,http://localhost:8000,http://localhost:5173,https://frolicking-centaur-716c31.netlify.app"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        case_sensitive=False
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            x.strip()
            for x in self.cors_origins.split(",")
            if x.strip()
        ]


settings = Settings()
