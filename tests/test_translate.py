"""Тесты API перевода."""
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import MagicMock

from app.config import Settings
from app.main import app
from app.dependencies import get_engine
from app.translator import TranslationEngine


def _make_mock_engine(is_ready: bool = True) -> MagicMock:
    mock = MagicMock(spec=TranslationEngine)
    mock.is_ready = is_ready
    mock.translate.return_value = ["Привет, как дела?"]
    mock.get_supported_languages.return_value = {
        "en": "eng_Latn",
        "ru": "rus_Cyrl",
        "de": "deu_Latn",
    }
    return mock


@pytest.fixture
def mock_engine():
    """Мокаем движок перевода для unit-тестов без модели."""
    mock = _make_mock_engine()

    def override():
        return mock

    app.dependency_overrides[get_engine] = override
    yield mock
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_translate_single(mock_engine, client):
    async with client:
        response = await client.post("/api/v1/translate", json={
            "text": "Hello, how are you?",
            "source_lang": "en",
            "target_lang": "ru",
        })
    assert response.status_code == 200
    data = response.json()
    assert data["translated_text"] == "Привет, как дела?"
    assert data["source_lang"] == "eng_Latn"
    assert data["target_lang"] == "rus_Cyrl"


@pytest.mark.asyncio
async def test_translate_empty_text(mock_engine, client):
    async with client:
        response = await client.post("/api/v1/translate", json={
            "text": "",
            "source_lang": "en",
            "target_lang": "ru",
        })
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_translate_text_too_long(mock_engine, client):
    async with client:
        response = await client.post("/api/v1/translate", json={
            "text": "x" * 6000,
            "source_lang": "en",
            "target_lang": "ru",
        })
    assert response.status_code == 400
    assert "слишком длинный" in response.json()["detail"]


@pytest.mark.asyncio
async def test_translate_unsupported_language(mock_engine, client):
    from app.exceptions import UnsupportedLanguageError
    mock_engine.translate.side_effect = UnsupportedLanguageError("zz")

    async with client:
        response = await client.post("/api/v1/translate", json={
            "text": "Hello",
            "source_lang": "zz",
            "target_lang": "ru",
        })
    assert response.status_code == 400
    assert "Неизвестный языковой код" in response.json()["detail"]


@pytest.mark.asyncio
async def test_translate_batch(mock_engine, client):
    mock_engine.translate.return_value = ["Привет", "Мир"]

    async with client:
        response = await client.post("/api/v1/translate/batch", json={
            "texts": ["Hello", "World"],
            "source_lang": "en",
            "target_lang": "ru",
        })
    assert response.status_code == 200
    data = response.json()
    assert data["translations"] == ["Привет", "Мир"]
    assert data["count"] == 2
    assert data["source_lang"] == "eng_Latn"
    assert data["target_lang"] == "rus_Cyrl"


@pytest.mark.asyncio
async def test_get_languages(mock_engine, client):
    async with client:
        response = await client.get("/api/v1/languages")
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 3
    assert len(data["languages"]) == 3


@pytest.mark.asyncio
async def test_model_not_ready(client):
    """Тест: модель не загружена — dependency поднимает ModelNotReadyError."""
    mock = _make_mock_engine(is_ready=False)

    def override():
        from app.exceptions import ModelNotReadyError
        raise ModelNotReadyError

    app.dependency_overrides[get_engine] = override
    try:
        async with client:
            response = await client.post("/api/v1/translate", json={
                "text": "Hello",
                "source_lang": "en",
                "target_lang": "ru",
            })
        assert response.status_code == 503
        assert "загружается" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_health(client):
    async with client:
        response = await client.get("/health")
    assert response.status_code == 200
