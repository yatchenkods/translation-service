import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.exceptions import (
    ModelNotReadyError,
    UnsupportedLanguageError,
    TextTooLongError,
    model_not_ready_handler,
    unsupported_language_handler,
    text_too_long_handler,
)
from app.metrics import create_metrics_app
from app.models import HealthResponse
from app.translator import TranslationEngine
from app.routes.translate import router as translate_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle: загружаем модель при старте, освобождаем при остановке."""
    logger.info("Запуск сервиса перевода...")
    settings = get_settings()
    engine = TranslationEngine(settings)
    engine.load_model()
    app.state.engine = engine
    yield
    logger.info("Остановка сервиса.")


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Сервис машинного перевода на базе NLLB-200 + CTranslate2. "
        "Поддерживает 200+ языков. Работает на CPU с int8 квантизацией."
    ),
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Exception handlers
app.add_exception_handler(ModelNotReadyError, model_not_ready_handler)
app.add_exception_handler(UnsupportedLanguageError, unsupported_language_handler)
app.add_exception_handler(TextTooLongError, text_too_long_handler)

# Роуты
app.include_router(translate_router)

# Prometheus metrics
metrics_app = create_metrics_app()
app.mount("/metrics", metrics_app)


@app.get("/health", response_model=HealthResponse, tags=["system"])
async def health():
    """Проверка состояния сервиса."""
    engine = getattr(app.state, "engine", None)
    model_loaded = engine.is_ready if engine else False
    return HealthResponse(
        status="ok" if model_loaded else "loading",
        model_loaded=model_loaded,
        version=settings.app_version,
    )
