from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    """Конфигурация сервиса перевода."""

    model_config = SettingsConfigDict(env_prefix="TRANSLATE_", env_file=".env")

    app_name: str = "Translation Service"
    app_version: str = "1.0.0"

    # Модель: варианты NLLB-200
    # - "facebook/nllb-200-distilled-600M"  (~1.2 GB RAM, быстрая)
    # - "facebook/nllb-200-distilled-1.3B"  (~2.6 GB RAM, лучше качество)
    # - "facebook/nllb-200-3.3B"            (~6.6 GB RAM, лучшее качество)
    model_name: str = "facebook/nllb-200-distilled-600M"

    # CTranslate2 конвертированная модель (путь к папке)
    ct2_model_path: str = "./models/nllb-200-distilled-600M-ct2"

    # Квантизация: "int8" для CPU, "float32" без квантизации
    compute_type: str = "int8"

    # Параметры инференса
    device: str = "cpu"
    inter_threads: int = 4   # потоки между операциями
    intra_threads: int = 0   # потоки внутри операции (0 = авто)
    beam_size: int = 4
    max_input_length: int = 512
    max_batch_size: int = 32

    # Rate limiting
    max_text_length: int = 5000

    # CORS
    cors_origins: list[str] = ["*"]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
