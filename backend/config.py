from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://churnuser:churnpass@localhost:5432/churndb"
    SECRET_KEY: str = "dev-secret-key"
    ENV: str = "development"
    ML_MODELS_DIR: str = "./ml_models"
    DATA_DIR: str = "./data"

    class Config:
        env_file = ".env"
        extra = "ignore"

@lru_cache()
def get_settings():
    return Settings()

settings = get_settings()
