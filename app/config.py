from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    chroma_host: str = "localhost"
    chroma_port: int = 8000
    app_host: str = "0.0.0.0"
    app_port: int = 8080
    log_level: str = "INFO"
    data_dir: str = "./data"
    confidence_threshold: float = 0.75
    model_name: str = "claude-sonnet-4-20250514"
    knowledge_base_dir: str = "./knowledge_base"
    embedding_provider: str = "anthropic"  # "anthropic" or "sentence-transformers"

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
