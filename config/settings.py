"""
Configuration settings for Invoice DMS Application
Supports development and production environments
"""

from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional
import os
 

class Settings(BaseSettings):
    """Application Settings"""
    
    # Environment
    ENV: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "DEBUG"
    
    # Database
    DB_HOST: str = "localhost"
    DB_PORT: int = 5433
    DB_USER: str = "postgres"
    DB_PASSWORD: str = "password"
    DB_NAME: str = "vectordb"


    
    # Connection string
    @property
    def DATABASE_URL(self) -> str:
        return f"postgresql+psycopg2://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
    
    # Ollama Configuration
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "mistral"
    
    # LLM Settings
    EMBEDDING_MODEL: str = "nomic-embed-text"
    TEMPERATURE: float = 0.3
    MAX_TOKENS: int = 2000
    
    # API Settings
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_RELOAD: bool = True
    
    # File Upload Settings
    MAX_UPLOAD_SIZE: int = 52428800  # 50MB
    ALLOWED_FORMATS: list = ["pdf"]
    UPLOAD_DIR: str = "uploads"
    
    # RAG Settings
    TOP_K_RESULTS: int = 5
    SIMILARITY_THRESHOLD: float = 0.5
    
    # Application
    APP_NAME: str = "Invoice DMS"
    APP_VERSION: str = "1.0.0"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get settings instance"""
    return Settings()
