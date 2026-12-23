import os
from typing import Dict, Any, Optional
from ...utils.dict_loader import load_dict

API_URL = "https://vps.sundadigi.com/indexes/kamus/search"
TOKEN_ENV = "SUNDADIGI_TOKEN"

class SundaDigiException(Exception):
    pass

def query_sundadigi(word: str, use_online: bool = False, token: Optional[str] = None) -> Dict[str, Any]:
    """
    Queries the Sunda dictionary. Uses an offline dataset if available.
    Akses online ke API SundaDigi bersifat opt-in (use_online=True) dan tidak aktif secara default,
    karena ketentuan akses layanan tersebut belum diverifikasi. Akses online memerlukan token milik
    sendiri dari pengelola SundaDigi, lewat parameter token atau variabel lingkungan SUNDADIGI_TOKEN.
    """
    sunda_dict = load_dict('sunda_dict.json')
    word_lower = word.lower()

    if word_lower in sunda_dict:
        return {
            "query": word,
            "status": "found",
            "source": "offline_sunda_database",
            "definitions": [sunda_dict[word_lower]]
        }

    if not use_online:
        return {
            "query": word,
            "status": "not_found",
            "source": "offline_sunda_database"
        }

    token = token or os.environ.get(TOKEN_ENV)
    if not token:
        raise SundaDigiException(
            f"Akses online memerlukan token SundaDigi. Isi parameter token atau variabel lingkungan {TOKEN_ENV}."
        )

    import requests

    headers = {
        'User-Agent': 'saka-nlp',
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }
    
    # Meilisearch standard payload
    payload = {
        "q": word,
        "limit": 5
    }
    
    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=10)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as e:
        raise SundaDigiException(f"Failed to fetch from SundaDigi API: {e}")
        
    hits = data.get('hits', [])
    
    if not hits:
        return {
            "query": word,
            "status": "not_found",
            "source": "https://sundadigi.com/"
        }
        
    definitions = []
    for hit in hits:
        # Actual SundaDigi Meilisearch fields: 'entry', 'definition', 'tipe', 'sumber'
        entry_word = hit.get('entry', '')
        definition = hit.get('definition', '')
        tipe = hit.get('tipe', '')
        
        if definition:
            entry = f"[{tipe}] {entry_word}: {definition}" if tipe else f"{entry_word}: {definition}"
            definitions.append(entry.strip())
            
    if not definitions:
        # Final fallback
        for hit in hits:
            definitions.append(str(hit))

    return {
        "query": word,
        "status": "found",
        "source": "https://sundadigi.com/",
        "definitions": definitions[:5]
    }
