"""
Ядро сервиса: загрузка модели NLLB-200 через CTranslate2 и выполнение перевода.

Используется NLLB-200 (No Language Left Behind) от Meta — модель машинного
перевода, поддерживающая 200+ языков. CTranslate2 обеспечивает быстрый
инференс на CPU с int8 квантизацией.
"""

import logging
import ctranslate2
from transformers import AutoTokenizer
from pathlib import Path

from app.config import Settings
from app.exceptions import ModelNotReadyError, UnsupportedLanguageError
from app.languages import LANG_CODE_MAP, resolve_lang_code

logger = logging.getLogger(__name__)


class TranslationEngine:
    """Движок перевода на базе NLLB-200 + CTranslate2."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._translator: ctranslate2.Translator | None = None
        self._tokenizer = None
        self._is_ready = False

    @property
    def is_ready(self) -> bool:
        return self._is_ready

    def load_model(self) -> None:
        """Загружает модель CTranslate2 и токенизатор."""
        model_path = Path(self._settings.ct2_model_path)

        if not model_path.exists():
            logger.info("CT2 модель не найдена. Конвертируем из HuggingFace...")
            self._convert_model(self._settings.model_name, str(model_path), self._settings.compute_type)

        logger.info("Загрузка CT2 модели из %s...", model_path)
        self._translator = ctranslate2.Translator(
            str(model_path),
            device=self._settings.device,
            compute_type=self._settings.compute_type,
            inter_threads=self._settings.inter_threads,
            intra_threads=self._settings.intra_threads,
        )

        logger.info("Загрузка токенизатора %s...", self._settings.model_name)
        self._tokenizer = AutoTokenizer.from_pretrained(
            self._settings.model_name,
            clean_up_tokenization_spaces=True,
        )

        self._is_ready = True
        logger.info("Модель перевода загружена и готова к работе.")

    def _convert_model(self, model_name: str, output_dir: str, quantization: str) -> None:
        """Конвертирует HuggingFace модель в формат CTranslate2."""
        logger.info("Конвертация %s -> CTranslate2 (%s)...", model_name, quantization)
        ct2_converter = ctranslate2.converters.TransformersConverter(model_name)
        ct2_converter.convert(output_dir, quantization=quantization)
        logger.info("Модель сконвертирована и сохранена в %s", output_dir)

    def translate(
        self,
        texts: list[str],
        source_lang: str,
        target_lang: str,
    ) -> list[str]:
        """
        Переводит список текстов с исходного языка на целевой.

        Args:
            texts: Список строк для перевода.
            source_lang: Код исходного языка (ISO 639-1 или FLORES-200).
            target_lang: Код целевого языка (ISO 639-1 или FLORES-200).

        Returns:
            Список переведённых строк.
        """
        if not self._is_ready:
            raise ModelNotReadyError

        src_code = resolve_lang_code(source_lang)
        tgt_code = resolve_lang_code(target_lang)

        # Устанавливаем исходный язык для токенизатора
        self._tokenizer.src_lang = src_code

        # Токенизация: текст -> subword токены
        tokenized_inputs = []
        for text in texts:
            tokens = self._tokenizer.convert_ids_to_tokens(
                self._tokenizer.encode(text, truncation=True, max_length=self._settings.max_input_length)
            )
            tokenized_inputs.append(tokens)

        # Целевой префикс — код языка перевода
        target_prefix = [[tgt_code]] * len(tokenized_inputs)

        # Перевод через CTranslate2
        results = self._translator.translate_batch(
            tokenized_inputs,
            target_prefix=target_prefix,
            batch_type="tokens",
            max_batch_size=self._settings.max_batch_size * self._settings.max_input_length,
            beam_size=self._settings.beam_size,
        )

        # Декодирование: subword токены -> текст
        translations = []
        for result in results:
            # Убираем код целевого языка из начала
            hypothesis = result.hypotheses[0]
            if tgt_code in hypothesis:
                hypothesis.remove(tgt_code)

            translated_text = self._tokenizer.decode(
                self._tokenizer.convert_tokens_to_ids(hypothesis)
            )
            translations.append(translated_text)

        return translations

    def get_supported_languages(self) -> dict[str, str]:
        """Возвращает маппинг поддерживаемых языков."""
        return dict(LANG_CODE_MAP)
