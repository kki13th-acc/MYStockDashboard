from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # API 설정
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    debug: bool = True
    
    # CORS 설정
    cors_origins: List[str] = ["http://localhost:3000", "http://localhost:5173"]
    
    # 데이터베이스 설정 (Phase 2)
    database_url: str = "sqlite:///./stockl.db"
    
    # Redis 설정 (Phase 2)
    redis_url: str = "redis://localhost:6379"
    
    # OpenAI 설정 (Phase 3)
    openai_api_key: str = ""
    google_api_key: str = ""
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()