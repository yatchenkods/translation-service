from fastapi import Request
from fastapi.responses import JSONResponse


class ModelNotReadyError(Exception):
    pass


class UnsupportedLanguageError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(
            f"Неизвестный языковой код: '{code}'. "
            f"Используйте ISO 639-1 (en, ru, de...) или FLORES-200 (eng_Latn, rus_Cyrl...)"
        )


class TextTooLongError(Exception):
    def __init__(self, length: int, max_length: int):
        self.length = length
        self.max_length = max_length
        super().__init__(f"Текст слишком длинный ({length} символов). Максимум {max_length}.")


async def model_not_ready_handler(request: Request, exc: ModelNotReadyError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Модель ещё загружается."})


async def unsupported_language_handler(request: Request, exc: UnsupportedLanguageError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


async def text_too_long_handler(request: Request, exc: TextTooLongError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})
