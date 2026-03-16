from pydantic import BaseModel, Field


class TranslationRequest(BaseModel):
    """Запрос на перевод."""
    text: str = Field(
        ...,
        min_length=1,
        description="Текст для перевода",
        examples=["Hello, how are you?"],
    )
    source_lang: str = Field(
        ...,
        min_length=2,
        description="Код исходного языка (ISO 639-1: en, ru, de... или FLORES-200: eng_Latn)",
        examples=["en"],
    )
    target_lang: str = Field(
        ...,
        min_length=2,
        description="Код целевого языка",
        examples=["ru"],
    )


class BatchTranslationRequest(BaseModel):
    """Запрос на пакетный перевод."""
    texts: list[str] = Field(
        ...,
        min_length=1,
        max_length=32,
        description="Список текстов для перевода (до 32 элементов)",
    )
    source_lang: str = Field(..., min_length=2, examples=["en"])
    target_lang: str = Field(..., min_length=2, examples=["ru"])


class TranslationResponse(BaseModel):
    """Ответ с переводом."""
    translated_text: str
    source_lang: str
    target_lang: str


class BatchTranslationResponse(BaseModel):
    """Ответ на пакетный перевод."""
    translations: list[str]
    source_lang: str
    target_lang: str
    count: int


class LanguageInfo(BaseModel):
    """Информация о языке."""
    code: str
    flores_code: str


class LanguagesResponse(BaseModel):
    """Список поддерживаемых языков."""
    languages: list[LanguageInfo]
    count: int


class HealthResponse(BaseModel):
    """Статус сервиса."""
    status: str
    model_loaded: bool
    version: str
