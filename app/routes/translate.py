import logging
import time
from fastapi import APIRouter, Depends

from app.config import get_settings, Settings
from app.dependencies import get_engine
from app.exceptions import TextTooLongError
from app.languages import resolve_lang_code
from app.metrics import REQUEST_COUNT, REQUEST_LATENCY, ACTIVE_TRANSLATIONS
from app.models import (
    TranslationRequest,
    TranslationResponse,
    BatchTranslationRequest,
    BatchTranslationResponse,
    LanguagesResponse,
    LanguageInfo,
)
from app.translator import TranslationEngine

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["translation"])


@router.post("/translate", response_model=TranslationResponse)
async def translate(
    request: TranslationRequest,
    engine: TranslationEngine = Depends(get_engine),
    settings: Settings = Depends(get_settings),
):
    """
    Перевод одного текста.

    Принимает текст, исходный и целевой язык.
    Возвращает переведённый текст.
    """
    if len(request.text) > settings.max_text_length:
        raise TextTooLongError(len(request.text), settings.max_text_length)

    ACTIVE_TRANSLATIONS.inc()
    try:
        start = time.perf_counter()
        results = engine.translate(
            texts=[request.text],
            source_lang=request.source_lang,
            target_lang=request.target_lang,
        )
        elapsed = time.perf_counter() - start

        src_code = resolve_lang_code(request.source_lang)
        tgt_code = resolve_lang_code(request.target_lang)

        REQUEST_COUNT.labels(endpoint="translate", source_lang=src_code, target_lang=tgt_code).inc()
        REQUEST_LATENCY.labels(endpoint="translate").observe(elapsed)
        logger.info("Перевод выполнен за %.3fs", elapsed)

        return TranslationResponse(
            translated_text=results[0],
            source_lang=src_code,
            target_lang=tgt_code,
        )
    finally:
        ACTIVE_TRANSLATIONS.dec()


@router.post("/translate/batch", response_model=BatchTranslationResponse)
async def translate_batch(
    request: BatchTranslationRequest,
    engine: TranslationEngine = Depends(get_engine),
):
    """
    Пакетный перевод нескольких текстов за один запрос.

    Эффективнее, чем множественные одиночные запросы,
    так как CTranslate2 оптимизирует батч-инференс.
    """
    ACTIVE_TRANSLATIONS.inc()
    try:
        start = time.perf_counter()
        results = engine.translate(
            texts=request.texts,
            source_lang=request.source_lang,
            target_lang=request.target_lang,
        )
        elapsed = time.perf_counter() - start

        src_code = resolve_lang_code(request.source_lang)
        tgt_code = resolve_lang_code(request.target_lang)

        REQUEST_COUNT.labels(endpoint="translate_batch", source_lang=src_code, target_lang=tgt_code).inc()
        REQUEST_LATENCY.labels(endpoint="translate_batch").observe(elapsed)
        logger.info("Пакетный перевод %d текстов за %.3fs", len(request.texts), elapsed)

        return BatchTranslationResponse(
            translations=results,
            source_lang=src_code,
            target_lang=tgt_code,
            count=len(results),
        )
    finally:
        ACTIVE_TRANSLATIONS.dec()


@router.get("/languages", response_model=LanguagesResponse)
async def get_languages(engine: TranslationEngine = Depends(get_engine)):
    """Возвращает список поддерживаемых языков."""
    langs = engine.get_supported_languages()
    language_list = [
        LanguageInfo(code=code, flores_code=flores)
        for code, flores in langs.items()
    ]
    return LanguagesResponse(languages=language_list, count=len(language_list))
