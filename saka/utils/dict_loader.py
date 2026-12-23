"""
Loader terpusat untuk file kamus JSON di saka/dict.

Setiap file dibaca dan di-parse paling banyak sekali per proses (lru_cache).
Modul lain (analyzer, slang, translator, plugin) memakai fungsi ini agar tidak
ada lagi pembacaan ulang file yang sama saat import.
"""
import json
import os
from functools import lru_cache
from typing import Any, Dict, FrozenSet

DICT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dict')


@lru_cache(maxsize=None)
def load_dict(filename: str) -> Dict[str, Any]:
    """
    Mengembalikan isi kamus JSON. Entri '_meta' dibuang.
    Mengembalikan {} jika file tidak ada atau rusak.

    PENTING: hasilnya dibagi antar pemanggil (shared). Jangan dimodifikasi.
    """
    try:
        with open(os.path.join(DICT_DIR, filename), 'r', encoding='utf-8') as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    raw.pop('_meta', None)
    return raw


@lru_cache(maxsize=None)
def load_word_set(filename: str) -> FrozenSet[str]:
    """Memuat daftar kata (.txt) dari saka/dict; baris berawalan '#' diabaikan."""
    path = os.path.join(DICT_DIR, filename)
    with open(path, encoding='utf-8') as f:
        return frozenset(w for line in f if not line.startswith('#') for w in line.split())
