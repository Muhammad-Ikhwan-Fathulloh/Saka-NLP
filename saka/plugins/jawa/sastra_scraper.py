from typing import Dict, Any
from ...utils.dict_loader import load_dict

class SastraException(Exception):
    pass

def query_sastra(word: str, use_online: bool = False) -> Dict[str, Any]:
    """
    Pencarian di kamus Jawa bawaan (disusun sendiri, MIT). Tidak ada akses online;
    parameter use_online diabaikan dan dipertahankan agar pemanggilan lama tidak error.
    """
    entry = load_dict('jawa_dict.json').get(word.lower())
    if entry:
        return {"query": word, "status": "found", "source": "saka_jawa_dict", "definitions": [entry]}
    return {"query": word, "status": "not_found", "source": "saka_jawa_dict"}
