"""Translations. Source texts are English; locales/<language>.json maps an English text to its translation.

  from core.i18n import t
  t('commits 7d')                                   -> 'коммиты 7д' with "language": "ru"
  t('{count} commits', count=5)                     -> placeholders are filled after translation

The language comes from the project config ("language", default "en") and is set once per run by collect.py.
A text missing in the locale file stays English. The page's own texts (template.html) use the same files.
"""
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCALES = os.path.join(HERE, 'locales')

_language = 'en'
_texts = {}


def available():
    return ['en'] + sorted(name[:-5] for name in os.listdir(LOCALES) if name.endswith('.json'))


def table(language):
    """{english: translation} of a language; empty for English."""
    if language == 'en':
        return {}
    path = os.path.join(LOCALES, language + '.json')
    if not os.path.isfile(path):
        raise ValueError(f"unknown language: {language} (available: {', '.join(available())})")
    with open(path, encoding='utf-8') as file:
        return {key: value for key, value in json.load(file).items() if not key.startswith('_')}


def set_language(language):
    global _language, _texts
    _texts = table(language)
    _language = language


def language():
    return _language


def t(text, **values):
    translated = _texts.get(text, text)
    return translated.format(**values) if values else translated
