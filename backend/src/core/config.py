from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()

class Settings(BaseSettings):
    MONGO_DB_URI: str

    STAG_ORIGN_URL_REGEX: str
    STAG_AUTH_BASE_URL: str

    model_config = SettingsConfigDict(env_file="./../.env",extra="ignore")


config = Settings()
