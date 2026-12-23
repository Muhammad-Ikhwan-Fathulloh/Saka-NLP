"""
Membangun saka/dict/*_dict.json dan register_pairs.json dari tabel CSV di folder ini.

Cara pakai: ubah CSV, lalu jalankan `python kamus/build_dict.py` dari mana saja.
Di dalam sel, "/" memisahkan alternatif dan "-" berarti belum ada padanan yang diyakini.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / 'saka' / 'dict'
LANGS = ('sunda', 'jawa', 'bali', 'minang', 'batak')
META = {
    'sumber': 'Disusun sendiri oleh proyek Saka-NLP (folder kamus/), tidak disalin dari kamus mana pun.',
    'lisensi': 'MIT',
    'status': 'draf; belum ditinjau penutur asli',
}


def rows(name):
    with open(HERE / name, encoding='utf-8', newline='') as f:
        yield from csv.DictReader(f)


def split(cell):
    return [p.strip() for p in cell.split('/') if p.strip() and p.strip() != '-']


def main():
    dicts = {lang: {} for lang in LANGS}
    pairs = {}

    def add(lang, word, meanings, note=''):
        entry = dicts[lang].setdefault(word.lower(), {'arti': [], 'keterangan': note})
        entry['arti'] += [m for m in meanings if m not in entry['arti']]

    for r in rows('kosakata.csv'):
        for lang in LANGS:
            for word in split(r[lang]):
                add(lang, word, split(r['indonesia']))

    for r in rows('tingkat_tutur.csv'):
        lang, meanings = r['bahasa'], split(r['indonesia'])
        forms = {k: r[k].strip() for k in ('halus', 'netral', 'kasar')}
        for m in meanings:
            pairs.setdefault(lang, {})[m] = forms
        add(lang, forms['netral'], meanings)
        for level in ('halus', 'kasar'):
            if forms[level] != forms['netral']:
                add(lang, forms[level], meanings, level)
        # "diri" = bentuk sopan untuk diri sendiri; kosong bila sama dengan "halus"
        if r['diri'].strip():
            forms['diri'] = r['diri'].strip()
            add(lang, forms['diri'], meanings, 'halus untuk diri sendiri')

    for r in rows('tambahan.csv'):
        add(r['bahasa'], r['kata'], split(r['arti']), r['keterangan'])

    def dump(name, data):
        with open(OUT / name, 'w', encoding='utf-8', newline='\n') as f:
            json.dump({'_meta': META, **data}, f, ensure_ascii=False, indent=2)
            f.write('\n')

    for lang, entries in dicts.items():
        dump(f'{lang}_dict.json', {w: {'arti': ', '.join(e['arti']), 'keterangan': e['keterangan']}
                                   for w, e in entries.items()})
        print(f'{lang}: {len(entries)} entri')
    dump('register_pairs.json', pairs)
    print('tingkat tutur:', {k: len(v) for k, v in pairs.items()})


if __name__ == '__main__':
    main()
