from pydantic_settings import BaseSettings
from datetime import timedelta

class Settings(BaseSettings):
    SECRET_KEY: str
    JWT_SECRET_KEY: str
    JWT_ACCESS_TOKEN_EXPIRES: timedelta = timedelta(hours=24)
    SQLALCHEMY_DATABASE_URI: str
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    ACCESS_TOKEN_MONTES:str
    URL_MONTES:str
    ACCESS_TOKEN_ROYLAL_LOOK: str
    URL_TOTALBOAT: str
    URL_SOUTHCO: str
    URL_ARTERIORS: str
    ACCESS_TOKEN_TOTALBOAT: str
    ACCESS_TOKEN_SOUTHCO: str
    ACCESS_TOKEN_ARTERIORS: str
    URL_ROYLAL_LOOK: str
    DATA_PIPELINE_OF_SHOPIFY_TEST:str
    URL_SHOPIFY_TEST: str
    ADMIN_NAMES: str
    ADMIN_USERNAMES:str
    ADMIN_EMAILS: str
    ADMIN_PASSWORDS: str


    class Config:
        env_file = ".env"

settings = Settings()