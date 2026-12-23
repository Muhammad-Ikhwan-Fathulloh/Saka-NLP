"""Tes data kamus bawaan: kelengkapan, normalisasi tanpa salah ganti, dan akar kata Indonesia."""
import csv
from pathlib import Path

import pytest

from saka import analyze, dict_translate, normalize
from saka.utils.dict_loader import load_dict

ROOT = Path(__file__).resolve().parent.parent
LANGS = ('sunda', 'jawa', 'bali', 'minang', 'batak')


@pytest.mark.parametrize('lang', LANGS)
def test_dictionary_size_and_shape(lang):
    entries = load_dict(f'{lang}_dict.json')
    assert len(entries) >= 800
    assert all(e['arti'] and 'keterangan' in e for e in entries.values())


@pytest.mark.parametrize('lang', LANGS)
def test_json_in_sync_with_csv(lang):
    entries = load_dict(f'{lang}_dict.json')
    with open(ROOT / 'kamus' / 'kosakata.csv', encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            for word in row[lang].split('/'):
                assert word == '-' or word.lower() in entries


@pytest.mark.parametrize('text', [
    'saya liburan ke bali naik kapal',
    'dia orang padang yang galak',
    'turn on the light, ring me',
    'tangan kanan dan lima jari',
    'bagian timur nusa tenggara punya tambak dan surau',
    'abang ojek di kuta suka kopi',
])
def test_normalize_keeps_ordinary_words(text):
    assert normalize(text) == text


def test_normalize_slang():
    assert normalize('gw gabisa dtg bsk') == 'saya tidak bisa datang besok'


@pytest.mark.parametrize('lang,register,expected', [
    ('jawa', 'halus', 'panjenengan sampun dhahar'),
    ('jawa', 'netral', 'sampeyan sampun nedha'),
    ('jawa', 'kasar', 'kowe wis mangan'),
    ('sunda', 'halus', 'anjeun parantos tuang'),
    ('sunda', 'kasar', 'maneh geus nyatu'),
    ('bali', 'halus', 'ragane sampun ngajeng'),
    ('bali', 'kasar', 'cai suba ngamah'),
])
def test_registers(lang, register, expected):
    assert dict_translate('kamu sudah makan', lang, register) == expected


@pytest.mark.parametrize('word,root', [
    pair.split(':') for pair in (
        'pekerjaan:kerja pekerja:kerja kebersihan:bersih perjalanan:jalan makanan:makan membeli:beli '
        'berjalan:jalan pelajaran:ajar belajar:ajar menulis:tulis kehidupan:hidup minuman:minum '
        'permainan:main memakan:makan memakai:pakai mengambil:ambil menyapu:sapu mengatakan:kata '
        'keberanian:berani penyanyi:nyanyi memasak:masak menari:tari menanti:nanti bukunya:buku '
        'sekolah:sekolah masukan:masuk berikan:beri bekerja:kerja pemerintahan:perintah mengirimkan:kirim'
    ).split()
])
def test_indonesian_roots(word, root):
    assert analyze(word)['root'] == root


def test_regional_word_not_split_as_indonesian():
    assert analyze('busan')['root'] == 'busan'


def test_minang_compound():
    result = analyze('bundokanduang')
    assert result['root'] == 'bundo kanduang'
    assert result['regional_matches'] == ['minang']


def test_sundadigi_online_requires_own_token(monkeypatch):
    from saka.plugins.sunda.sundadigi_scraper import SundaDigiException, query_sundadigi
    monkeypatch.delenv('SUNDADIGI_TOKEN', raising=False)
    with pytest.raises(SundaDigiException, match='SUNDADIGI_TOKEN'):
        query_sundadigi('kata-yang-tidak-ada', use_online=True)
