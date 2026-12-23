from typing import Dict, Any, FrozenSet, List, Optional, Tuple
from functools import lru_cache
from ..utils.dict_loader import load_dict, load_word_set

# Kamus daerah dimuat secara lazy (saat pertama kali dicek), bukan saat import paket
_REGIONAL_FILES: Tuple[Tuple[str, str], ...] = (
    ('sunda', 'sunda_dict.json'),
    ('jawa', 'jawa_dict.json'),
    ('bali', 'bali_dict.json'),
    ('minang', 'minang_dict.json'),
    ('batak', 'batak_dict.json'),
)

@lru_cache(maxsize=None)
def _regional_dicts() -> Tuple[Tuple[str, Dict[str, Any]], ...]:
    return tuple((lang, load_dict(fname)) for lang, fname in _REGIONAL_FILES)

@lru_cache(maxsize=None)
def _compound_prefixes() -> Dict[str, str]:
    """Meratakan semua pola compound dari compounds.json ke satu dict."""
    flat: Dict[str, str] = {}
    for lang_patterns in load_dict('compounds.json').values():
        if not isinstance(lang_patterns, dict):
            continue
        for k, v in lang_patterns.items():
            # Handle both simple string and structured object {"replacement": "..."}
            flat[k] = v['replacement'] if isinstance(v, dict) else v
    return flat

_LEGACY_ATTRS = {
    '_SUNDA_DICT': 'sunda_dict.json',
    '_JAWA_DICT': 'jawa_dict.json',
    '_BALI_DICT': 'bali_dict.json',
    '_MINANG_DICT': 'minang_dict.json',
    '_BATAK_DICT': 'batak_dict.json',
}

def __getattr__(name: str):
    # Kompatibilitas: nama modul lama (mis. _BATAK_DICT) tetap bisa diimpor, tanpa memuat saat import
    if name in _LEGACY_ATTRS:
        return load_dict(_LEGACY_ATTRS[name])
    if name == '_COMPOUND_PREFIXES':
        return _compound_prefixes()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

def check_dict(w: str) -> List[str]:
    return [lang for lang, d in _regional_dicts() if w in d]

# (awalan, huruf luluh yang dikembalikan, huruf awal akar yang diizinkan; '' = bebas)
_ID_PREFIX_RULES: Tuple[Tuple[str, str, str], ...] = (
    ('me', '', 'lmnrwy'), ('mem', 'p', ''), ('mem', '', 'bfpv'), ('men', 't', ''), ('men', '', 'cdjtsz'),
    ('meny', 's', ''), ('meng', 'k', ''), ('meng', '', 'aiueoghkq'), ('menge', '', ''),
    ('pe', '', ''), ('pem', 'p', ''), ('pem', '', 'bfpv'), ('pen', 't', ''), ('pen', '', 'cdjtsz'),
    ('peny', 's', ''), ('peng', 'k', ''), ('peng', '', 'aiueoghkq'), ('per', '', ''),
    ('ber', '', ''), ('be', '', 'rk'), ('ter', '', ''), ('te', '', 'r'),
    ('di', '', ''), ('ke', '', ''), ('se', '', ''),
)
_ID_SUFFIXES = ('', 'kan', 'an', 'i')


def _strip_indonesian_prefixes(word: str, roots: FrozenSet[str]) -> Optional[Tuple[str, List[str]]]:
    """Lepas hingga tiga awalan (terpendek dulu) sampai tersisa kata dasar yang dikenal."""
    queue: List[Tuple[str, List[str]]] = [(word, [])]
    for _ in range(4):
        for stem, prefixes in queue:
            if stem in roots:
                return stem, prefixes
            # bel-/pel- hanya muncul pada "ajar"
            if stem in ('belajar', 'pelajar'):
                return 'ajar', prefixes + [stem[:3]]
        queue = [
            (restored + stem[len(p):], prefixes + [p])
            for stem, prefixes in queue
            for p, restored, initials in _ID_PREFIX_RULES
            if stem.startswith(p) and len(stem) >= len(p) + 2
            and (not initials or stem[len(p)] in initials)
        ]
    return None


def _analyze_indonesian(word: str) -> Optional[Tuple[str, List[str], List[str]]]:
    """Kembalikan (akar, awalan, akhiran) bila kata turunan dari kata dasar Indonesia yang dikenal."""
    roots = load_word_set('kata_dasar.txt')
    # "berikan" adalah beri+kan, bukan ber+ikan
    if word not in roots and word.endswith('kan') and word[:-3] in roots:
        return word[:-3], [], ['kan']
    for particle in ('', 'kah', 'lah', 'pun'):
        if not word.endswith(particle):
            continue
        base = word[:len(word) - len(particle)]
        for pronoun in ('', 'ku', 'mu', 'nya'):
            if not base.endswith(pronoun):
                continue
            stem = base[:len(base) - len(pronoun)]
            for suffix in _ID_SUFFIXES:
                if not stem.endswith(suffix) or len(stem) - len(suffix) < 2:
                    continue
                found = _strip_indonesian_prefixes(stem[:len(stem) - len(suffix)], roots)
                if found:
                    return found[0], found[1], [s for s in (suffix, pronoun, particle) if s]
    return None


@lru_cache(maxsize=10000)
def analyze(word: str) -> Dict[str, Any]:
    """
    Analyzes the morphology of an Indonesian word using a hybrid approach.
    Uses regional dictionaries for validation and early stopping, and falls back
    to a greedy heuristic stemmer for unknown limits.
    """
    word = word.lower()
    original_word = word
    
    prefixes = []
    suffixes = []
    regional_matches = check_dict(word)
    
    # Turunan dari kata dasar Indonesia didahulukan (mis. "makanan" -> "makan"), kecuali kata itu
    # lema daerah dengan arti lain (mis. "busan" = "tadi" dalam bahasa Bali, bukan "bus" + "-an")
    is_indonesian = not regional_matches or any(
        word in d[word]['arti'].split(', ') for _, d in _regional_dicts() if word in d
    )
    indonesian = _analyze_indonesian(word) if is_indonesian else None
    if indonesian:
        root, prefixes, suffixes = indonesian
        regional_matches = regional_matches or check_dict(root)
        return {
            'root': root, 'prefixes': prefixes, 'suffixes': suffixes,
            'type': 'regional' if regional_matches else 'unknown',
            'regional_matches': regional_matches
        }

    # If the base word is already valid, no need to stem!
    if regional_matches:
        return {
            'root': word, 'prefixes': [], 'suffixes': [],
            'type': 'regional', 'regional_matches': regional_matches
        }

    # 1. Particles and Pronouns
    for p in ['kah', 'lah', 'pun']:
        if word.endswith(p) and len(word) >= len(p) + 3:
            suffixes.insert(0, p)
            word = word[:-len(p)]
            break
            
    for p in ['ku', 'mu', 'nya']:
        if word.endswith(p) and len(word) >= len(p) + 3:
            suffixes.insert(0, p)
            word = word[:-len(p)]
            break

    # 2. Derivational Suffixes
    # We attempt derivation, check dictionary.
    valid_suffixes = ['kan', 'an', 'i', 'keun', 'eun', 'na', 'aken', 'ake', 'ana', 'en', 'ne', 'e']
    valid_suffixes.sort(key=len, reverse=True)

    for p in valid_suffixes:
        if word.endswith(p) and len(word) >= len(p) + 3:
            suffixes.insert(0, p)
            word = word[:-len(p)]
            regional_matches = check_dict(word)
            break

    if regional_matches:
        return {
            'root': word, 'prefixes': prefixes, 'suffixes': suffixes,
            'type': 'regional', 'regional_matches': regional_matches
        }

    # 3. Prefix stripping with morphophonemic rules validation
    indo_prefix_rules = [
        ('meny', 's'), ('peny', 's'),
        ('meng', 'k'), ('peng', 'k'), ('meng', ''), ('peng', ''),
        ('mem', 'p'), ('pem', 'p'), ('mem', ''), ('pem', ''),
        ('men', 't'), ('pen', 't'), ('men', ''), ('pen', ''),
        ('ber', ''), ('bel', ''), ('per', ''), ('ter', ''), ('me', ''), ('pe', ''), ('di', ''), ('ke', ''), ('se', ''), ('be', '')
    ]
    regional_prefix_rules = [
        ('dipika', ''), ('pika', ''), ('barang', ''), ('silih', ''), ('mipa', ''), ('nga', ''), 
        ('dak', ''), ('kok', ''), ('tak', ''), ('mbok', ''), ('sa', ''), ('pa', ''), ('pi', ''), ('ka', ''), ('ti', ''), ('ba', ''),
        ('ma', ''), ('ta', ''), ('pa', ''),
        # Batak Toba prefixes (Nababan 1981, §4.6)
        ('manga', ''), ('mang', ''), ('mam', ''), ('man', ''), ('mar', ''), ('par', ''), ('tar', ''), ('pam', ''), ('pan', ''),

        ('hum', ''), ('him', ''), ('um', ''), ('pam', ''), ('ham', ''),
        # Batak Karo prefixes (Woollams 1996, §3.3-3.6)
        ('nge', ''), ('nge', 'g'), ('er', ''), ('per', ''), ('ke', ''), ('pe', ''), ('ter', ''),
    ]
    all_prefix_rules = indo_prefix_rules + regional_prefix_rules

    # Pre-sort fallback prefixes by length descending (only Indonesian for purely blind stripping)
    fallback_prefixes = list(dict.fromkeys([p for p, _ in indo_prefix_rules]))
    fallback_prefixes.sort(key=len, reverse=True)

    for _ in range(2):
        stripped = False
        
        # Phase A: Try stripping and check if it yields a valid dictionary root
        for p, replacement in all_prefix_rules:
            if word.startswith(p) and len(word) >= len(p) + 3:
                candidate = replacement + word[len(p):]
                m = check_dict(candidate)
                if m:
                    word = candidate
                    prefixes.append(p)
                    regional_matches = m
                    stripped = True
                    break
                    
        # Phase B: Greedily strip without phonemic reconstruction (Indonesian V1 fallback)
        if not stripped and not regional_matches:
            for p in fallback_prefixes:
                if word.startswith(p) and len(word) >= len(p) + 3:
                    word = word[len(p):]
                    prefixes.append(p)
                    stripped = True
                    break

        if regional_matches or not stripped:
            break

    # 4. Handle Compound Words (Kata Majemuk Serangkai)
    # Check if the fallback root needs to be split
    if not regional_matches:
        for cp, replacement in _compound_prefixes().items():
            if word.startswith(cp) and len(word) >= len(cp) + 3:
                if cp == "sebar" and word == "sebarang":
                    continue
                word = f"{replacement}{word[len(cp):]}"
                break

    # Re-check in case the compound resolution formed a known word 
    # (Though highly unlikely for regional, good standard practice)
    if not regional_matches:
        regional_matches = check_dict(word)

    word_type = 'regional' if regional_matches else 'unknown'

    return {
        'root': word,
        'prefixes': prefixes,
        'suffixes': suffixes,
        'type': word_type,
        'regional_matches': regional_matches
    }

async def async_analyze(word: str) -> Dict[str, Any]:
    """
    Asynchronous morphological analysis.
    """
    return analyze(word)
