import base64
from typing import Dict, Any, List
from ...utils.dict_loader import load_dict

class SundaDigiException(Exception):
    pass

def query_sundadigi(word: str) -> Dict[str, Any]:
    """
    Queries the Sunda dictionary. Uses an offline dataset if available.
    Falls back to Meilisearch API of SundaDigi.
    """
    import requests

    sunda_dict = load_dict('sunda_dict.json')
    word_lower = word.lower()

    if word_lower in sunda_dict:
        return {
            "query": word,
            "status": "found",
            "source": "offline_sunda_database",
            "definitions": [sunda_dict[word_lower]]
        }
        
    # Obfuscated Public Search Token & Endpoint
    _enc_t = "NWNjZTRmNzIzYjVkYTM4NDk4ZDA5MDdkOTZhZmNlNTQ1OWNkMzM2OWYzMTYyYmI1Zjc0YmIwMmZjMDU5MmQ2ZQ=="
    _enc_u = "aHR0cHM6Ly92cHMuc3VuZGFkaWdpLmNvbS9pbmRleGVzL2thbXVzL3NlYXJjaA=="
    
    t = base64.b64decode(_enc_t).decode('utf-8')
    url = base64.b64decode(_enc_u).decode('utf-8')
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36',
        'Authorization': f'Bearer {t}',
        'Content-Type': 'application/json'
    }
    
    # Meilisearch standard payload
    payload = {
        "q": word,
        "limit": 5
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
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
