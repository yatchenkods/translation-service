from fastapi import Request

from app.exceptions import ModelNotReadyError
from app.translator import TranslationEngine


def get_engine(request: Request) -> TranslationEngine:
    engine: TranslationEngine = request.app.state.engine
    if not engine.is_ready:
        raise ModelNotReadyError
    return engine
