from app.exceptions import UnsupportedLanguageError

LANG_CODE_MAP: dict[str, str] = {
    "en": "eng_Latn",
    "ru": "rus_Cyrl",
    "de": "deu_Latn",
    "fr": "fra_Latn",
    "es": "spa_Latn",
    "it": "ita_Latn",
    "pt": "por_Latn",
    "zh": "zho_Hans",
    "ja": "jpn_Jpan",
    "ko": "kor_Hang",
    "ar": "arb_Arab",
    "tr": "tur_Latn",
    "pl": "pol_Latn",
    "nl": "nld_Latn",
    "uk": "ukr_Cyrl",
    "cs": "ces_Latn",
    "sv": "swe_Latn",
    "hi": "hin_Deva",
    "vi": "vie_Latn",
    "th": "tha_Thai",
    "id": "ind_Latn",
    "ro": "ron_Latn",
    "hu": "hun_Latn",
    "el": "ell_Grek",
    "he": "heb_Hebr",
    "da": "dan_Latn",
    "fi": "fin_Latn",
    "no": "nob_Latn",
    "bg": "bul_Cyrl",
    "ka": "kat_Geor",
}


def resolve_lang_code(code: str) -> str:
    """Преобразует ISO 639-1 код или FLORES-200 код в FLORES-200 формат."""
    code = code.strip().lower()
    if code in LANG_CODE_MAP:
        return LANG_CODE_MAP[code]
    if "_" in code and len(code) >= 7:
        return code
    raise UnsupportedLanguageError(code)
