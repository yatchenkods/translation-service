#!/usr/bin/env python3
"""
Скрипт конвертации HuggingFace модели NLLB-200 в формат CTranslate2.

Запуск:
    python convert_model.py
    python convert_model.py --model facebook/nllb-200-distilled-1.3B --quantization int8

Модель конвертируется один раз и далее используется сервисом.
"""
import argparse
import ctranslate2


def main():
    parser = argparse.ArgumentParser(description="Конвертация NLLB модели в CTranslate2")
    parser.add_argument(
        "--model",
        default="facebook/nllb-200-distilled-600M",
        help="Имя модели на HuggingFace",
    )
    parser.add_argument(
        "--output",
        default="./models/nllb-200-distilled-600M-ct2",
        help="Путь для сохранения CT2 модели",
    )
    parser.add_argument(
        "--quantization",
        default="int8",
        choices=["int8", "int16", "float32"],
        help="Тип квантизации (int8 рекомендуется для CPU)",
    )
    args = parser.parse_args()

    print(f"Конвертация {args.model} -> {args.output} ({args.quantization})...")
    converter = ctranslate2.converters.TransformersConverter(args.model)
    converter.convert(args.output, quantization=args.quantization)
    print(f"Готово! Модель сохранена в {args.output}")


if __name__ == "__main__":
    main()
