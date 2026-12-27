# Lisensi Data dan Sumber Rujukan Saka-NLP

Seluruh kode dan data yang disertakan di Saka-NLP berlisensi [MIT](LICENSE). Data kamus, slang, dan stopword disusun sendiri oleh proyek ini, bukan disalin dari sumber rujukan.

| Berkas di `saka/dict/` | Isi |
| --- | --- |
| `sunda_dict.json`, `jawa_dict.json`, `bali_dict.json`, `minang_dict.json`, `batak_dict.json` | Kosakata dasar bahasa daerah |
| `register_pairs.json` | Pasangan tingkat tutur halus, netral, kasar |
| `slang.json` | Kata slang umum |
| `stopwords.txt` | Kata fungsi bahasa Indonesia |
| `kata_dasar.txt` | Kata dasar bahasa Indonesia untuk analisis morfologi |
| `compounds.json` | Pola kata majemuk |

Data ini masih draf dan belum ditinjau penutur asli. Koreksi dan kontribusi (dengan lisensi MIT, hasil karya sendiri) sangat diterima.

### Mengoreksi atau menambah kosakata

Kamus daerah dan tingkat tutur dibangun dari tabel CSV di folder [`kamus/`](kamus/), jadi jangan mengubah JSON-nya langsung:

- `kosakata.csv`: satu baris per konsep, lima bahasa berdampingan
- `tingkat_tutur.csv`: pasangan halus, netral, kasar (Jawa, Sunda, Bali); kolom `diri` adalah bentuk sopan untuk diri sendiri, kosong bila sama dengan `halus`
- `tambahan.csv`: sapaan, istilah budaya, dan kata dialek (termasuk Batak Karo dan Mandailing)

Tanda `/` memisahkan alternatif dan `-` berarti belum ada padanan yang diyakini. Setelah mengubah tabel, jalankan `python kamus/build_dict.py`.

## Inspirasi dan rujukan

Saka-NLP dimulai pada 8 April 2026. Sejak v0.4.0 (23 Desember 2026), seluruh data kamus disusun sendiri, sebagai bentuk hormat kepada karya dan lisensi para sumber di bawah ini.

Saka-NLP terinspirasi oleh karya berikut. Materinya tetap milik pemiliknya masing-masing dan tidak disertakan dalam paket.

- [SundaDigi](https://sundadigi.com/)
- [KBBI Daring](https://kbbi.kemendikdasmen.go.id/)
- [KamusBatak.Com](https://www.kamusbatak.com/)
- [BASAbali Wiki](https://basabali.org/)
- [Sastra.org](https://www.sastra.org/) (Yayasan Sastra Lestari)
- [Tala Stopwords](https://github.com/masdevid/ID-Stopwords)
- [Twitter COVID-19 Lexicon](https://github.com/evanmartua34/Twitter-COVID19-Indonesia-Sentiment-Analysis---Lexicon-Based)
- Nababan (1981), *A Grammar of Toba-Batak*. [DOI:10.15144/PL-D37](https://doi.org/10.15144/PL-D37)
- Woollams (1996), *A Grammar of Karo Batak*. [DOI:10.15144/PL-C130](https://doi.org/10.15144/PL-C130)
