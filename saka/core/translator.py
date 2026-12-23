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
AUTO_REGISTER = 'otomatis'
_SELF = 'diri'  # internal: halus, tetapi untuk diri sendiri (mis. Jawa "kula nedha", bukan "kula dhahar")
_REGISTER_TARGET = {'halus': 1, 'netral': 0, 'kasar': -1, _SELF: 1}
_REGISTER_ALIASES = {
    'alus': 'halus', 'krama': 'halus', 'sopan': 'halus',
    'biasa': 'netral', 'umum': 'netral',
    'ngoko': 'kasar', 'akrab': 'kasar',
    'auto': AUTO_REGISTER,
}

# Petunjuk tingkat tutur pada teks Indonesia, dipakai bila register tidak diset
_RUDE_CUES = frozenset('gue gw gua gwe lu lo loe elu elo bro coy cuy woi woy njir anjir anjay '
                       'bego goblok tolol bacot kampret sialan'.split())
_HONORIFIC_CUES = frozenset('anda bapak pak ibu bu beliau tuan nyonya saudara saudari mohon '
                            'silakan hormat yth'.split())
_CASUAL_CUES = frozenset('aku kamu kau kalian nggak enggak gak ga ngga udah aja banget dong deh sih '
                         'nih kok yuk'.split())

# Penentu acuan orang, agar kata penghormatan tidak dipakai untuk diri sendiri
_SELF_WORDS = frozenset('saya aku kami gue gw gua gwe'.split())
_OTHER_WORDS = frozenset('kamu anda kau engkau kalian dia ia beliau mereka bapak pak ibu bu ayah kakek nenek '
                         'paman bibi guru teman tamu tuan nyonya saudara lu lo loe elu elo'.split())
_OWN_KIN = frozenset('anak adik cucu istri suami'.split())
_PREPOSITIONS = frozenset('untuk bagi dengan kepada pada dari ke oleh seperti di sama buat'.split())
_POSSESSED = _OWN_KIN | frozenset(
    'rumah nama umur usia badan tubuh kepala rambut wajah muka mata telinga kuping hidung mulut gigi '
    'tangan kaki perut baju pakaian makanan kakak keluarga buku uang teman ibu bapak ayah kakek nenek '
    'paman bibi guru surat obat pekerjaan desa kampung sekolah'.split())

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
_PARTICLES = ('lah', 'kah', 'pun')  # tidak punya padanan akhiran langsung, jadi dilepas
_ACTIVE_PREFIXES = ('me', 'ber')  # kata kerja daerah di kamus sudah berbentuk aktif


def _attach_suffix(base: str, suffix: str, lang: str, register: str) -> str:
    """Pasang padanan akhiran Indonesia pada kata daerah."""
    if suffix in _PARTICLES:
        return base
    if suffix.endswith('nya') and suffix != 'nya':
        return _attach_suffix(base + suffix[:-3], 'nya', lang, register)
    polite = register in ('halus', _SELF)
    vowel = base[-1] in 'aeiou'
    if suffix == 'nya':
        if lang == 'jawa':
            if polite:
                return base + ('nipun' if vowel else 'ipun')
            return base + ('ne' if vowel else 'e')
        if lang == 'bali':
            return base + ('nyane' if polite else 'nne' if vowel else 'ne')
        return base + {'sunda': 'na', 'minang': 'nyo', 'batak': 'na'}[lang]
    if suffix in ('ku', 'mu'):
        if lang == 'batak':
            return base + {'ku': 'hu', 'mu': 'mu'}[suffix]
        if lang == 'jawa' and register == 'kasar':
            return base + suffix
        # Sunda, Jawa sopan, Bali, Minang memakai kata ganti terpisah: "nami abdi", "rumah ambo"
        owner = 'kamu' if suffix == 'mu' else 'saya' if polite else 'aku'
        return f"{base} {_lang_index(lang, register)[owner]}"
    return base + suffix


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


def _build_candidates(raw: Dict[str, object]) -> Dict[str, List[Tuple[int, int, int, str]]]:
    """
    Membalik kamus (daerah -> arti) menjadi (arti Indonesia -> kandidat kata daerah).
    Setiap kandidat menyimpan skor tingkat tutur, posisi arti (arti utama didahulukan), dan
    urutan kemunculan (untuk tie-break).
    Satu pass O(total arti), tanpa pencarian linear saat lookup.
    """
    cands: Dict[str, List[Tuple[int, int, int, str]]] = {}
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
        for position, m in enumerate(_MEANING_SPLIT_RE.split(str(data['arti']))):
            m = m.strip().lower()
            # Format kamus sering "bahasa - mengindonesia": ambil bagian terakhir
            if " - " in m:
                m = m.split(" - ")[-1].strip()
            if not m or (m, cleaned) in seen:
                continue
            seen.add((m, cleaned))
            cands.setdefault(m, []).append((score, position, order, cleaned))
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
def _candidates(lang: str) -> Dict[str, List[Tuple[int, int, int, str]]]:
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
        best = min(options, key=lambda o: (abs(o[0] - target), o[1], o[2]))
        index[meaning] = best[3]
    for indo, forms in _register_pairs().get(lang, {}).items():
        form = forms.get(register) or (forms.get('halus') if register == _SELF else None)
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

    # 1. Pengulangan: "teman-teman"
    left, dash, right = word.partition('-')
    if dash and left == right:
        base = _translate_word(left, lang, register)
        return f"{base}-{base}" if base else None

    # 2. Akhiran saja
    for suf in _SUFFIXES:
        if word.endswith(suf) and len(word) > len(suf) + 2:
            stem = word[:-len(suf)]
            base = index.get(stem)
            if base is None and suf in ('nya', 'ku', 'mu') + _PARTICLES:
                base = _translate_word(stem, lang, register)  # "makanannya", "temanku"
            if base:
                return _attach_suffix(base, suf, lang, register)

    # 3. Awalan, dengan atau tanpa akhiran
    for suf in ('',) + _SUFFIXES:
        if not word.endswith(suf):
            continue
        for pre in _PREFIXES:
            if not word.startswith(pre) or len(word) <= len(pre) + len(suf) + 2:
                continue
            base = index.get(word[len(pre):len(word) - len(suf)])
            if base and pre == 'di' and base[0] in 'mn':
                continue  # bentuk aktif bersengau tidak bisa dipasifkan dengan menempelkan "di-"
            if base:
                if pre.startswith(_ACTIVE_PREFIXES):
                    local = ''
                elif pre == 'di' and lang == 'jawa' and register in ('halus', _SELF):
                    local = 'dipun'
                else:
                    local = pre
                return local + (_attach_suffix(base, suf, lang, register) if suf else base)
    return None


def _match_case(src: str, repl: str) -> str:
    if src.isupper() and len(src) > 1:
        return repl.upper()
    if src.istitle():
        return repl[:1].upper() + repl[1:]
    return repl


def _normalize_register(register: Optional[str]) -> str:
    reg = (register or AUTO_REGISTER).lower().strip()
    reg = _REGISTER_ALIASES.get(reg, reg)
    if reg != AUTO_REGISTER and reg not in REGISTERS:
        raise ValueError(f"register tidak dikenal: {register!r}. "
                         f"Pilih salah satu: {', '.join(REGISTERS)}, atau {AUTO_REGISTER}")
    return reg


def detect_register(text: str) -> str:
    """
    Menebak tingkat tutur yang cocok dari teks Indonesia.

    - kata gaul/kasar ("gue", "lu")             -> 'kasar'
    - sapaan hormat ("Anda", "Bapak", "mohon")  -> 'halus'
    - ragam santai ("aku", "kamu", "nggak")     -> 'netral'
    - gaul bercampur sapaan hormat              -> 'netral'
    - tanpa petunjuk                            -> 'halus' (paling aman)
    """
    words = {t.lower() for t in tokenize(text)}
    honorific = not words.isdisjoint(_HONORIFIC_CUES)
    if not words.isdisjoint(_RUDE_CUES):
        return 'netral' if honorific else 'kasar'
    if honorific:
        return 'halus'
    return 'netral' if not words.isdisjoint(_CASUAL_CUES) else 'halus'


def resolve_register(register: Optional[str], text: str) -> str:
    """Register yang diset pemanggil, atau hasil detect_register bila tidak diset."""
    reg = _normalize_register(register)
    return detect_register(text) if reg == AUTO_REGISTER else reg


def _join_hyphenated(tokens: List[str], text: str) -> List[str]:
    """Satukan lagi kata bertanda hubung yang dipecah tokenizer ("teman-teman")."""
    out: List[str] = []
    i = 0
    while i < len(tokens):
        if i + 2 < len(tokens) and tokens[i + 1] == '-':
            joined = f"{tokens[i]}-{tokens[i + 2]}"
            if _WORD_RE.match(joined) and joined in text:
                out.append(joined)
                i += 3
                continue
        out.append(tokens[i])
        i += 1
    return out


def _is_word(tokens: List[str], i: int) -> bool:
    return 0 <= i < len(tokens) and _WORD_RE.match(tokens[i]) is not None


def _self_reference(tokens: List[str]) -> List[bool]:
    """
    Tandai token yang mengacu pada diri pembicara. Heuristik: subjek adalah orang yang terakhir
    disebut dalam kalimat, dan kata benda milik mengikuti pemiliknya ("rumah saya", "rumah Bapak").
    """
    marks: List[bool] = []
    subject_is_self = False
    for i, token in enumerate(tokens):
        word = token.lower()
        prev = tokens[i - 1].lower() if _is_word(tokens, i - 1) else ''
        nxt = tokens[i + 1].lower() if _is_word(tokens, i + 1) else ''
        if token in ('.', '!', '?'):
            subject_is_self = False
        elif word in _SELF_WORDS or word in _OTHER_WORDS:
            # "ke rumah saya" / "untuk Bapak" bukan subjek
            if prev not in _PREPOSITIONS and prev not in _POSSESSED:
                subject_is_self = word in _SELF_WORDS
            elif prev in _OWN_KIN:
                subject_is_self = word in _SELF_WORDS  # "anak saya sakit" ikut merendah
        mark = subject_is_self
        if word in _POSSESSED and nxt in _SELF_WORDS:
            mark = True
        elif word in _POSSESSED and nxt in _OTHER_WORDS:
            mark = False
        elif word.endswith('ku') and word[:-2] in _POSSESSED:
            mark = True
        elif word.endswith(('mu', 'nya')) and word[:-2 if word.endswith('mu') else -3] in _POSSESSED:
            mark = False
        marks.append(mark)
    return marks


@lru_cache(maxsize=None)
def _max_phrase_words(lang: str, register: str) -> int:
    return max((k.count(' ') + 1 for k in _lang_index(lang, register)), default=1)


def _translate_slang(word: str, lang: str, register: str) -> Optional[str]:
    """Kata gaul diterjemahkan lewat bentuk bakunya ("gue" -> "saya", "gabisa" -> "tidak bisa")."""
    standard = load_dict('slang.json').get(word)
    if not isinstance(standard, str):
        return None
    if standard == 'saya' and register == 'kasar':
        standard = 'aku'
    index = _lang_index(lang, register)
    return index.get(standard) or ' '.join(
        _translate_word(w, lang, register) or w for w in standard.split())


def dict_translate(text: str, target_lang: str, register: Optional[str] = None) -> str:
    """
    Menerjemahkan teks Bahasa Indonesia secara harfiah (word-by-word) ke bahasa daerah.
    Berdasarkan data dictionary (kamus) lokal yang tersedia di package.

    Bahasa yang didukung: sunda, jawa, bali, minang, batak
    register: 'halus' (sopan/krama), 'netral', atau 'kasar' (ngoko/akrab). Bila tidak diset,
    dipilih otomatis dari teksnya (lihat detect_register). Minang dan Batak belum punya
    pasangan tingkat tutur, sehingga hasilnya hampir sama untuk semua register.
    Kata yang tidak ada di kamus dibiarkan apa adanya.
    """
    lang = (target_lang or '').lower().strip()
    if lang not in _LANG_FILES:
        return text
    reg = resolve_register(register, text)

    tokens = _join_hyphenated(tokenize(text), text)  # mempertahankan tanda baca dan struktur
    n = len(tokens)
    self_marks = _self_reference(tokens) if reg == 'halus' else [False] * n
    max_words = _max_phrase_words(lang, reg)
    pieces: List[str] = []
    i = 0
    while i < n:
        t = tokens[i]
        if not _WORD_RE.match(t):
            pieces.append(t)
            i += 1
            continue
        word = t.lower()
        follower = tokens[i + 1].lower() if _is_word(tokens, i + 1) else ''
        if reg == 'halus' and t in ('Bapak', 'Ibu') and follower not in _SELF_WORDS:
            pieces.append(t)  # sapaan hormat dipertahankan
            i += 1
            continue
        if lang == 'batak' and word in ('saya', 'aku') and i and tokens[i - 1].lower() in _POSSESSED:
            pieces[-1] += 'hu'  # milik: "goarhu" (nama saya)
            i += 1
            continue
        word_reg = _SELF if self_marks[i] else reg
        index = _lang_index(lang, word_reg)
        # Frasa terpanjang didahulukan (mis. "terima kasih", "hari ini")
        size = 1
        while size < max_words and _is_word(tokens, i + size):
            size += 1
        while size > 1:
            hit = index.get(' '.join(tokens[i:i + size]).lower())
            if hit:
                break
            size -= 1
        else:
            hit = _translate_word(word, lang, word_reg) or _translate_slang(word, lang, word_reg)
        pieces.append(_match_case(t, hit) if hit else t)
        i += size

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
