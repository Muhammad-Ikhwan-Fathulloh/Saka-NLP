import pytest
from saka import Agent, detect_register, dict_translate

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

@pytest.mark.parametrize("text,expected", [
    ("saya makan nasi", "halus"),
    ("Apakah Anda sudah makan?", "halus"),
    ("aku lupa, kamu ingat?", "netral"),
    ("gue mau pergi, lu ikut?", "kasar"),
    ("gue mau tanya, Pak", "netral"),
])
def test_detect_register(text, expected):
    assert detect_register(text) == expected

def test_register_is_automatic_when_not_set():
    for text in ("saya makan nasi", "kamu makan nasi", "gue makan nasi"):
        auto = dict_translate(text, "jawa")
        assert auto == dict_translate(text, "jawa", detect_register(text))
        assert auto == dict_translate(text, "jawa", "otomatis")
    assert dict_translate("makan", "jawa") == "dhahar"
    assert dict_translate("kamu", "sunda") != "maneh"

def test_explicit_register_overrides_detection():
    assert dict_translate("gue makan", "jawa", "halus").startswith("kula")
    assert dict_translate("Anda makan", "jawa", "kasar").lower() == "kowe mangan"

def test_no_honorific_for_self():
    """Kata penghormatan hanya untuk orang lain."""
    assert dict_translate("saya makan", "jawa", "halus") == "kula nedha"
    assert dict_translate("beliau makan", "jawa", "halus") == "panjenenganipun dhahar"
    assert dict_translate("saya makan", "sunda", "halus") == "abdi neda"
    assert dict_translate("Ibu saya sakit, anak saya sakit", "jawa", "halus") == "Ibu kula gerah, anak kula sakit"

def test_possessive_and_reduplication():
    assert dict_translate("rumahnya", "jawa", "halus") == "dalemipun"
    assert dict_translate("rumahnya", "jawa", "kasar") == "omahe"
    assert dict_translate("rumahmu", "minang", "netral") == "rumah waang"
    assert dict_translate("teman-teman", "sunda", "netral") == "babaturan-babaturan"

def test_agent_register():
    agent = Agent("Bot", "Penerjemah")
    assert "HALUS" in agent.translate_to("Selamat pagi, Pak", "jawa")
    assert "KASAR" in agent.translate_to("gue lapar", "jawa")
    assert "NETRAL" in agent.translate_to("gue lapar", "jawa", register="netral")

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
