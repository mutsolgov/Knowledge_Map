"""Application configuration."""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Neo4j
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "scientific_klubok_2024"

    # Yandex AI Studio
    YANDEX_API_KEY: str = ""
    YANDEX_FOLDER_ID: str = ""
    YANDEX_GPT_MODEL: str = "yandexgpt/latest"
    YANDEX_GPT_LITE_MODEL: str = "yandexgpt-lite/latest"
    YANDEX_EMBED_DOC_MODEL: str = "text-search-doc/latest"
    YANDEX_EMBED_QUERY_MODEL: str = "text-search-query/latest"
    YANDEX_API_URL: str = "https://llm.api.cloud.yandex.net/foundationModels/v1"

    # ChromaDB
    CHROMA_PATH: str = "/data/chromadb"

    # Documents
    DOCUMENTS_PATH: str = "/data/sources"

    # Processing
    CHUNK_SIZE: int = 1500
    CHUNK_OVERLAP: int = 300
    BATCH_SIZE: int = 10
    MAX_TOKENS: int = 8000
    EMBEDDING_DIMENSION: int = 256

    class Config:
        env_file = ".env"
        extra = "allow"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
