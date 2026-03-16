# Translation Service

Сервис машинного перевода на базе **NLLB-200** + **CTranslate2** + **FastAPI**.

Поддерживает **200+ языков**, работает **без GPU** с int8 квантизацией на CPU.

## Архитектура

```
┌─────────────────────────────────────────────────┐
│  Client (curl / frontend / другой сервис)       │
└──────────────────┬──────────────────────────────┘
                   │ HTTP/JSON
                   ▼
┌─────────────────────────────────────────────────┐
│  FastAPI Application                            │
│  ├── POST /api/v1/translate     (одиночный)     │
│  ├── POST /api/v1/translate/batch (пакетный)    │
│  ├── GET  /api/v1/languages     (список языков) │
│  ├── GET  /health               (healthcheck)   │
│  └── GET  /metrics              (Prometheus)    │
└──────────────────┬──────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────┐
│  TranslationEngine (singleton)                  │
│  ├── CTranslate2 Translator (int8, CPU)         │
│  └── HuggingFace Tokenizer (NLLB SentencePiece) │
└──────────────────┬──────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────┐
│  NLLB-200-distilled-600M (CTranslate2 формат)  │
│  ~600 MB на диске, ~1.2 GB RAM                  │
└─────────────────────────────────────────────────┘
```

## Быстрый старт

### Docker (рекомендуется)

```bash
# Клонировать и запустить
docker-compose up --build

# Модель скачается и сконвертируется автоматически при первом запуске
```

### Локальная установка

```bash
# Создать виртуальное окружение
python -m venv .venv
source .venv/bin/activate

# Установить зависимости
pip install -e ".[dev]"

# Конвертировать модель в CTranslate2 формат (один раз перед первым запуском)
python convert_model.py

# Запустить сервис
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## API

### Перевод текста

```bash
curl -X POST http://localhost:8000/api/v1/translate \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Hello, how are you?",
    "source_lang": "en",
    "target_lang": "ru"
  }'
```

Ответ:
```json
{
  "translated_text": "Привет, как дела?",
  "source_lang": "eng_Latn",
  "target_lang": "rus_Cyrl"
}
```

### Пакетный перевод

```bash
curl -X POST http://localhost:8000/api/v1/translate/batch \
  -H "Content-Type: application/json" \
  -d '{
    "texts": ["Hello!", "Good morning.", "How are you?"],
    "source_lang": "en",
    "target_lang": "de"
  }'
```

### Список языков

```bash
curl http://localhost:8000/api/v1/languages
```

### Healthcheck

```bash
curl http://localhost:8000/health
```

### Prometheus метрики

```bash
curl http://localhost:8000/metrics
```

Экспортируемые метрики: `translation_requests_total`, `translation_latency_seconds`, `translation_active_count`.

## Конфигурация

Все параметры задаются через переменные окружения с префиксом `TRANSLATE_` или через файл `.env`:

| Переменная                   | По умолчанию                           | Описание                                      |
|-----------------------------|----------------------------------------|-----------------------------------------------|
| `TRANSLATE_MODEL_NAME`      | `facebook/nllb-200-distilled-600M`     | Модель HuggingFace                            |
| `TRANSLATE_CT2_MODEL_PATH`  | `./models/nllb-200-distilled-600M-ct2` | Путь к CT2 модели                             |
| `TRANSLATE_COMPUTE_TYPE`    | `int8`                                 | Квантизация (`int8` / `int16` / `float32`)    |
| `TRANSLATE_DEVICE`          | `cpu`                                  | Устройство (`cpu`)                            |
| `TRANSLATE_INTER_THREADS`   | `4`                                    | Потоки между операциями                       |
| `TRANSLATE_INTRA_THREADS`   | `0`                                    | Потоки внутри операции (`0` = авто)           |
| `TRANSLATE_BEAM_SIZE`       | `4`                                    | Размер beam search                            |
| `TRANSLATE_MAX_INPUT_LENGTH`| `512`                                  | Макс. длина в токенах (для CTranslate2)       |
| `TRANSLATE_MAX_TEXT_LENGTH` | `5000`                                 | Макс. длина текста в символах                 |
| `TRANSLATE_MAX_BATCH_SIZE`  | `32`                                   | Макс. размер батча                            |
| `TRANSLATE_CORS_ORIGINS`    | `["*"]`                                | Разрешённые CORS origins                      |

## Выбор модели

| Модель                    | Размер  | RAM     | Качество | Скорость |
|--------------------------|---------|---------|----------|----------|
| `nllb-200-distilled-600M` | ~600 MB | ~1.2 GB | ★★★☆     | ★★★★★   |
| `nllb-200-distilled-1.3B` | ~1.3 GB | ~2.6 GB | ★★★★     | ★★★★     |
| `nllb-200-3.3B`           | ~3.3 GB | ~6.6 GB | ★★★★★   | ★★★      |

Для CPU рекомендуется `distilled-600M` (лучший баланс) или `distilled-1.3B`.

## Языковые коды

Принимаются ISO 639-1 коды (`en`, `ru`, `de`) и FLORES-200 коды (`eng_Latn`, `rus_Cyrl`).
Маппинг хранится в `app/languages.py`.

## Тесты

```bash
# Все тесты (не требуют реальной модели)
pytest tests/ -v

# Один тест
pytest tests/test_translate.py::test_translate_single -v
```

## Технологический стек

- **NLLB-200** (Meta) — модель перевода на 200+ языков
- **CTranslate2** — оптимизированный инференс на CPU (int8)
- **FastAPI** — async HTTP API
- **Pydantic v2** — валидация данных и конфигурации
- **Prometheus** — метрики
- **Docker** — контейнеризация
