import pytest
from saka import dict_translate

def test_dict_translate_sunda_basic():
    """Test basic Indonesian to Sunda translation using dict"""
    result = dict_translate("saya", "sunda")
    # 'saya' should map to a Sundanese word like 'abdi' or 'kuring'
    assert result != "saya", f"Expected translation but got original: {result}"

def test_dict_translate_unknown_word_preserved():
    """Words not in dict should stay unchanged"""
    result = dict_translate("laptop", "sunda")
    assert "laptop" in result

def test_dict_translate_invalid_lang_returns_original():
    """Target language not supported should return original"""
    text = "saya makan nasi"
    result = dict_translate(text, "mars")
    assert result == text

def test_dict_translate_punctuation_preserved():
    """Punctuation should not be lost"""
    result = dict_translate("halo!", "sunda")
    assert "!" in result

def test_dict_translate_supported_languages():
    """All supported languages should not error"""
    for lang in ['sunda', 'jawa', 'bali', 'minang', 'batak']:
        result = dict_translate("saya", lang)
        assert isinstance(result, str)

def test_dict_translate_default_register_is_halus():
    """Default register is polite: 'kamu' must not map to the rude Sundanese 'maneh'"""
    assert dict_translate("kamu", "sunda").lower() == "anjeun"
    assert dict_translate("kamu", "jawa").lower() == "panjenengan"
    assert dict_translate("makan", "jawa").lower() == "dhahar"

def test_dict_translate_kasar_register():
    """Explicit 'kasar' register picks the informal forms"""
    assert dict_translate("kamu", "sunda", register="kasar").lower() == "maneh"
    assert dict_translate("makan", "jawa", register="kasar").lower() == "mangan"

def test_dict_translate_netral_register():
    assert dict_translate("kamu", "jawa", register="netral").lower() == "sampeyan"

def test_dict_translate_register_alias_and_invalid():
    assert dict_translate("kamu", "jawa", register="ngoko").lower() == "kowe"
    with pytest.raises(ValueError):
        dict_translate("kamu", "jawa", register="gaul")

def test_dict_translate_affix_keeps_register():
    """Affixed words reuse the register-specific root"""
    assert dict_translate("makanan", "jawa").lower() == "dhaharan"

def test_dict_translate_two_word_phrase():
    assert dict_translate("terima kasih", "sunda").lower() == "hatur nuhun"

def test_dict_translate_is_deterministic_and_cached():
    text = "saya makan nasi di rumah"
    assert dict_translate(text, "jawa") == dict_translate(text, "jawa")
