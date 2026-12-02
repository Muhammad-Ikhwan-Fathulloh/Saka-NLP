import json
import os
import re
from functools import lru_cache
from typing import Dict, List, Optional, Tuple
from .tokenizer import tokenize
from ..utils.dict_loader import load_dict

# ---------------------------------------------------------------------------
# Tingkat tutur (register): halus = sopan/krama/alus, netral = umum, kasar = ngoko/akrab
# ---------------------------------------------------------------------------
REGISTERS = ('halus', 'netral', 'kasar')
DEFAULT_REGISTER = 'halus'
_REGISTER_TARGET = {'halus': 1, 'netral': 0, 'kasar': -1}
_REGISTER_ALIASES = {
    'alus': 'halus', 'krama': 'halus', 'sopan': 'halus',
    'biasa': 'netral', 'umum': 'netral',
    'ngoko': 'kasar', 'akrab': 'kasar',
}

# Penanda tingkat tutur pada field "keterangan" kamus (mis. "halus untuk diri sendiri",
# "alus mider", "andap", "kasar/akrab"). \b dipakai agar "halus" tidak ikut terbaca sebagai "alus".
_POLITE_RE = re.compile(r'\b(halus|alus|mider|andap|singgih|sor)\b')
_RUDE_RE = re.compile(r'\bkasar\b')

_PAREN_RE = re.compile(r'\(.*?\)')
_DIGIT_RE = re.compile(r'\d+')
_MEANING_SPLIT_RE = re.compile(r'[,;\/]')
_WORD_RE = re.compile(r'^[A-Za-z\-]+$')
_PUNCT_RE = re.compile(r'^[.,!?;:]$')

# Afiks bahasa Indonesia dan versi lokal untuk akhiran tertentu
_PREFIXES = ('meng', 'meny', 'mem', 'men', 'me', 'peng', 'peny', 'pem', 'pen', 'pe',
             'ber', 'ter', 'di', 'ke', 'se')
_SUFFIXES = ('kannya', 'annya', 'nya', 'kan', 'an', 'lah', 'kah', 'pun', 'ku', 'mu')
_SUFFIX_LOCAL = {
    'sunda': {'nya': 'na'},
    'jawa': {'nya': 'ne'},
    'bali': {'nya': 'ne'},
    'minang': {'nya': 'nyo'},
    'batak': {'nya': 'na', 'ku': 'hu', 'mu': 'mi'},
}


def _register_score(keterangan: str) -> int:
    """+1 = halus, 0 = netral/tidak ditandai, -1 = kasar. Campuran halus+kasar dianggap netral."""
    k = (keterangan or '').lower()
    if not k:
        return 0
    polite = _POLITE_RE.search(k) is not None
    rude = _RUDE_RE.search(k) is not None
    if polite and rude:
        return 0
    if rude:
        return -1
    if polite:
        return 1
    return 0


def _build_candidates(raw: Dict[str, object]) -> Dict[str, List[Tuple[int, int, str]]]:
    """
    Membalik kamus (daerah -> arti) menjadi (arti Indonesia -> kandidat kata daerah).
    Setiap kandidat menyimpan skor tingkat tutur dan urutan kemunculan (untuk tie-break).
    Satu pass O(total arti), tanpa pencarian linear saat lookup.
    """
    cands: Dict[str, List[Tuple[int, int, str]]] = {}
    seen = set()
    order = 0
    for region_word, data in raw.items():
        if not (isinstance(data, dict) and 'arti' in data):
            continue
        cleaned = _PAREN_RE.sub('', region_word)
        cleaned = _DIGIT_RE.sub('', cleaned).strip(' -:').strip()
        if not cleaned:
            cleaned = region_word.strip()
        if not cleaned:
            continue
        score = _register_score(data.get('keterangan', ''))
        for m in _MEANING_SPLIT_RE.split(str(data['arti'])):
            m = m.strip().lower()
            # Format kamus sering "bahasa - mengindonesia": ambil bagian terakhir
            if " - " in m:
                m = m.split(" - ")[-1].strip()
            if not m or (m, cleaned) in seen:
                continue
            seen.add((m, cleaned))
            cands.setdefault(m, []).append((score, order, cleaned))
            order += 1
    return cands


_LANG_FILES = {
    'sunda': 'sunda_dict.json',
    'jawa': 'jawa_dict.json',
    'bali': 'bali_dict.json',
    'minang': 'minang_dict.json',
    'batak': 'batak_dict.json',
}


@lru_cache(maxsize=None)
def _candidates(lang: str) -> Dict[str, List[Tuple[int, int, str]]]:
    """Kandidat per bahasa, dibangun saat bahasa itu pertama kali dipakai (lazy)."""
    return _build_candidates(load_dict(_LANG_FILES[lang]))


@lru_cache(maxsize=None)
def _register_pairs() -> Dict[str, Dict[str, Dict[str, str]]]:
    """Pasangan kurasi (halus/netral/kasar) yang mengesampingkan peringkat otomatis."""
    return load_dict('register_pairs.json')


@lru_cache(maxsize=None)
def _lang_index(lang: str, register: str) -> Dict[str, str]:
    """
    Indeks Indonesia -> kata daerah untuk satu bahasa dan tingkat tutur.
    Dihitung sekali per (bahasa, register) lalu di-cache: lookup selanjutnya O(1).
    """
    target = _REGISTER_TARGET[register]
    index: Dict[str, str] = {}
    for meaning, options in _candidates(lang).items():
        # Pilih kandidat dengan jarak tingkat tutur terkecil; seri -> yang lebih dulu muncul
        best = min(options, key=lambda o: (abs(o[0] - target), o[1]))
        index[meaning] = best[2]
    for indo, forms in _register_pairs().get(lang, {}).items():
        form = forms.get(register)
        if form:
            index[indo] = form
    return index


@lru_cache(maxsize=262144)
def _translate_word(word: str, lang: str, register: str) -> Optional[str]:
    """Terjemahkan satu kata Indonesia (huruf kecil). Mengembalikan None jika tidak ditemukan."""
    index = _lang_index(lang, register)
    hit = index.get(word)
    if hit:
        return hit

    suffix_local = _SUFFIX_LOCAL.get(lang, {})

    # 1. Akhiran saja
    for suf in _SUFFIXES:
        if word.endswith(suf) and len(word) > len(suf) + 2:
            base = index.get(word[:-len(suf)])
            if base:
                return base + suffix_local.get(suf, suf)

    # 2. Awalan saja
    for pre in _PREFIXES:
        if word.startswith(pre) and len(word) > len(pre) + 2:
            base = index.get(word[len(pre):])
            if base:
                return pre + base

    # 3. Awalan + akhiran
    for pre in _PREFIXES:
        if not word.startswith(pre):
            continue
        for suf in _SUFFIXES:
            if word.endswith(suf) and len(word) > len(pre) + len(suf) + 2:
                base = index.get(word[len(pre):-len(suf)])
                if base:
                    return pre + base + suffix_local.get(suf, suf)
    return None


def _match_case(src: str, repl: str) -> str:
    if src.isupper():
        return repl.upper()
    if src.istitle():
        return repl.title()
    return repl


def _normalize_register(register: Optional[str]) -> str:
    reg = (register or DEFAULT_REGISTER).lower().strip()
    reg = _REGISTER_ALIASES.get(reg, reg)
    if reg not in _REGISTER_TARGET:
        raise ValueError(f"register tidak dikenal: {register!r}. Pilih salah satu: {', '.join(REGISTERS)}")
    return reg


def dict_translate(text: str, target_lang: str, register: str = DEFAULT_REGISTER) -> str:
    """
    Menerjemahkan teks Bahasa Indonesia secara harfiah (word-by-word) ke bahasa daerah.
    Berdasarkan data dictionary (kamus) lokal yang tersedia di package.

    Bahasa yang didukung: sunda, jawa, bali, minang, batak
    register: 'halus' (default, sopan/krama), 'netral', atau 'kasar' (ngoko/akrab).
    Kata yang tidak ada di kamus dibiarkan apa adanya.
    """
    lang = (target_lang or '').lower().strip()
    if lang not in _LANG_FILES:
        return text
    reg = _normalize_register(register)

    index = _lang_index(lang, reg)
    if not index:
        return text

    tokens = tokenize(text)  # mempertahankan tanda baca dan struktur
    n = len(tokens)
    pieces: List[str] = []
    i = 0
    while i < n:
        t = tokens[i]
        if _WORD_RE.match(t):
            # Frasa dua kata (mis. "terima kasih") diprioritaskan bila ada di indeks
            nxt = tokens[i + 1] if i + 1 < n else None
            if nxt is not None and _WORD_RE.match(nxt):
                hit = index.get(f"{t} {nxt}".lower())
                if hit:
                    pieces.append(_match_case(t, hit))
                    i += 2
                    continue
            repl = _translate_word(t.lower(), lang, reg)
            pieces.append(_match_case(t, repl) if repl else t)
        else:
            pieces.append(t)
        i += 1

    # Detokenisasi O(n): kumpulkan potongan lalu join (hindari konkatenasi string berulang)
    out: List[str] = []
    last = ''  # karakter terakhir yang sudah ditulis
    for idx, piece in enumerate(pieces):
        if _PUNCT_RE.match(piece) or piece.startswith("'"):
            chunk = piece
        elif idx > 0 and last and last != ' ':
            chunk = ' ' + piece
        else:
            chunk = piece
        if chunk:
            out.append(chunk)
            last = chunk[-1]
    return ''.join(out).strip()
