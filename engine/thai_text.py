"""Conservative Thai text handling for the TY Voice extension."""
import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DICTIONARY = ROOT / 'thai' / 'pronunciation-dictionary.json'


def normalize_text(value):
    if not isinstance(value, str):
        raise ValueError('text/spoken 必须是字符串')
    # NFC joins canonically equivalent Unicode sequences without stripping Thai
    # vowels, tone marks, punctuation, spaces, digits, or Latin model numbers.
    return unicodedata.normalize('NFC', value)


def contains_thai(value):
    """Detect Thai script without requiring a language field in the input."""
    return any('\u0e00' <= char <= '\u0e7f' for char in str(value or ''))


def dictionary():
    return json.loads(DICTIONARY.read_text(encoding='utf-8'))


def processing_fingerprint():
    import hashlib
    return hashlib.sha256(DICTIONARY.read_bytes()).hexdigest()


def suggested_spoken(value):
    """Apply only entries a Thai speaker has explicitly approved."""
    output = normalize_text(value)
    for entry in dictionary()['entries']:
        if entry.get('approved') and entry.get('source'):
            output = output.replace(entry['source'], entry['reading'])
    return output


def reject_oversized_unsegmented(text, index, limit=400):
    """Keep model input manageable without splitting a Thai grapheme by guess."""
    if len(text) > limit and not any(mark in text for mark in ' \n\r\t。！？!?；;'):
        raise ValueError(
            f'第 {index} 句超过 {limit} 个字符且没有自然停顿。'
            '请在导演稿中人工断句，避免损坏泰语词边界。'
        )
