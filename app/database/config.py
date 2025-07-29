"""
Это централизованная точка, где хранятся все параметры подключения
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from typing import Optional


class Settings(BaseSettings):

    POSTGRES_HOST: Optional[str] = None
    POSTGRES_PORT: Optional[str] = None
    POSTGRES_DB: Optional[str] = None 
    POSTGRES_USER: Optional[str] = None
    POSTGRES_PASS: Optional[str] = None

    @property
    def db_url(self) -> str:
        if self.POSTGRES_USER is None:
            raise ValueError("Пользователь БД не указан")
        if self.POSTGRES_PASS is None:
            raise ValueError("Пароль БД не указан")
        if self.POSTGRES_HOST is None:
            raise ValueError("Хост БД не указан")
        if self.POSTGRES_PORT is None:
            raise ValueError("Порт БД не указан")
        if self.POSTGRES_DB is None:
            raise ValueError("Имя БД не указано")
        return f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASS}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
    
    # @property
    # def db_url(self) -> str:
    #     return f"postgresql+psycopg2://{self.DB_USER}:{self.DB_PASS}@"\
    #     f"{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
    
    # model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

@lru_cache
def get_settings() -> Settings:
    return Settings()
