import os
import re
from functools import lru_cache
from typing import Dict, Optional, Set
from ..utils.dict_loader import load_dict, load_word_set

# Pola dikompilasi sekali (sebelumnya dikompilasi ulang untuk setiap entri kamus)
_WORD_RE = re.compile(r'^[a-z\-]+$')
_SPECIAL_CHARS_RE = re.compile(r'[êéèëôóòöûúùüâáàäîíìï]')
_NUMBERING_RE = re.compile(r'^\d+\s+')
_PAREN_RE = re.compile(r'\([^)]*\)')
_ABBREV_RE = re.compile(r'\b\w{1,4}\.\s*')
_ALPHA_SPACE_RE = re.compile(r'^[a-z\s\-]+$')
_SPLIT_SEMI_COMMA_RE = re.compile(r'[;,]')

def _build_indonesian_wordset(current_dir: str) -> Set[str]:
    """
    Build a comprehensive set of known Indonesian words by:
    1. Collecting all 'arti' values from clean regional dictionaries (bali, minang, sunda)
    2. Including a base set of common Indonesian vocabulary
    3. Including all values from slang.json
    """
    indo_words = {
        # Core function words, pronouns, and particles
        "dan", "atau", "tapi", "tetapi", "karena", "jika", "kalau", "maka",
        "yang", "ini", "itu", "di", "ke", "dari", "untuk", "dengan",
        "pada", "oleh", "akan", "sudah", "belum", "sedang", "telah",
        "tidak", "bukan", "jangan", "sangat", "lebih", "paling", "juga",
        "masih", "lagi", "saja", "semua", "setiap", "beberapa", "banyak",
        "sedikit", "saya", "aku", "kamu", "dia", "kita", "kami", "mereka",
        "apa", "siapa", "mana", "kapan", "mengapa", "bagaimana", "berapa",
        "ya", "baik", "sama", "lain", "antara", "setelah", "sebelum",
        "ada", "punya", "jadi", "seperti", "bisa", "harus", "boleh",
        "mau", "makan", "minum", "tidur", "pergi", "datang", "pulang",
        "beli", "jual", "tulis", "baca", "bicara", "dengar", "lihat",
        "rumah", "air", "tanah", "orang", "anak", "ibu", "ayah",
        "kakak", "adik", "teman", "besar", "kecil", "tinggi", "rendah",
        "hari", "bulan", "tahun", "pagi", "siang", "sore", "malam",
        "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh",
        "delapan", "sembilan", "sepuluh", "ratus", "ribu", "juta",
        "baru", "lama", "tua", "muda", "bagus", "jelek", "cepat", "lambat",
        "dekat", "jauh", "hitam", "putih", "merah", "biru", "hijau", "kuning",
        "umum", "kerja", "cari", "dapat", "tahu", "pikir", "rasa",
        "suka", "cinta", "benci", "takut", "bawa", "kasih", "buat",
        "main", "ambil", "masuk", "keluar", "naik", "turun", "jalan",
        "kau", "engkau", "kamu", "mu", "ku", "nya",
        "berapa", "kemana", "dimana", "kenapa", "mengapa",
        "sudah", "adalah", "merupakan", "menjadi", "sebagai",
        "kepada", "terhadap", "menuju", "tentang", "mengenai",
        "beserta", "bersama", "sendiri", "sebuah", "seorang",
        "budak", "pelayan", "abdi", "hamba",
        "rame", "ramai", "cantik", "indah", "bagus",
        "rumput", "sayur", "sayuran", "daging",
    }
    
    # Collect arti values from clean regional dicts (NOT jawa - too noisy)
    # load_dict memakai cache bersama, sehingga file ini tidak diparse ulang
    for dict_file in ('bali_dict.json', 'minang_dict.json', 'sunda_dict.json'):
        for info in load_dict(dict_file).values():
            if isinstance(info, dict) and 'arti' in info and info['arti']:
                for part in _SPLIT_SEMI_COMMA_RE.split(info['arti']):
                    word = part.strip().lower()
                    if word and _WORD_RE.match(word) and len(word) >= 2:
                        indo_words.add(word)

    # Also collect all values from slang.json
    for value in load_dict('slang.json').values():
        if not isinstance(value, str):
            continue
        for word in value.lower().split():
            clean = word.strip('.,;:!?()[]')
            if clean and _WORD_RE.match(clean) and len(clean) >= 2:
                indo_words.add(clean)

    indo_words |= load_word_set('kata_dasar.txt')
    return indo_words


def _clean_arti(raw_arti: str, indo_words: Set[str]) -> Optional[str]:
    """
    Cleans a raw 'arti' (meaning) string from regional dictionaries
    and extracts only the clean Indonesian translation word(s).
    """
    if not raw_arti:
        return None
    
    # Step 1: Take the first meaning (before ';')
    arti = raw_arti.split(';')[0].strip()

    # Step 2: Take the first part before ',' to get the primary translation
    arti = arti.split(',')[0].strip()

    # Step 3: Remove leading numbering like "1 ", "2 "
    arti = _NUMBERING_RE.sub('', arti).strip()

    # Step 4: Remove content in parentheses
    arti = _PAREN_RE.sub('', arti).strip()

    # Step 5: Remove common dictionary abbreviation markers
    arti = _ABBREV_RE.sub('', arti).strip()

    # Step 6: Remove trailing/leading punctuation
    arti = arti.strip('.,;:!? -')

    # Step 7: Skip if the result contains special regional characters
    if _SPECIAL_CHARS_RE.search(arti):
        return None
    
    # Step 8: Skip if the result is too long (more than 3 words)
    words = arti.split()
    if len(words) > 3:
        return None
    
    # Step 9: Skip if empty or single character
    if not arti or len(arti) < 2:
        return None
    
    result = arti.lower()
    
    # Step 10: Only alphabetic characters allowed
    if not _ALPHA_SPACE_RE.match(result):
        return None
    
    # Step 11: Verify ALL words in the result are known Indonesian words
    result_words = result.split()
    if not all(w in indo_words for w in result_words):
        return None
    
    return result


# Words that are definitely standard Indonesian and should NEVER be replaced
# These are common words that might also exist in regional dictionaries
# with Javanese/regional translations (the reverse of what we want)
_PROTECTED_INDONESIAN = {
    "makan", "minum", "tidur", "pergi", "datang", "pulang",
    "beli", "jual", "tulis", "baca", "bicara", "dengar", "lihat",
    "ambil", "bawa", "kasih", "buat", "kerja", "main", "cari",
    "dapat", "tahu", "pikir", "rasa", "suka", "cinta", "benci",
    "takut", "mau", "bisa", "harus", "boleh", "masuk", "keluar",
    "naik", "turun", "jalan", "lari", "duduk", "berdiri", "bangun",
    "kirim", "terima", "bayar", "tunggu", "panggil", "jawab",
    "tanya", "tolong", "bantu", "simpan", "buang", "cuci", "masak",
    "potong", "tarik", "dorong", "angkat", "taruh", "pakai", "lepas",
    "buka", "tutup", "mulai", "selesai", "coba", "ingat", "lupa",
    "rumah", "air", "tanah", "api", "angin", "hujan", "awan", "langit",
    "gunung", "laut", "sungai", "pohon", "bunga",
    "buah", "daun", "batu", "pasir", "kayu", "besi", "emas",
    "orang", "anak", "ibu", "ayah", "adik", "teman", "guru",
    "kepala", "tangan", "kaki", "mata", "telinga", "hidung", "mulut",
    "gigi", "rambut", "kulit", "darah", "tulang", "hati", "perut",
    "makanan", "minuman", "pakaian", "sepatu", "buku", "meja", "kursi",
    "pintu", "jendela", "dinding", "lantai", "atap",
    "besar", "kecil", "tinggi", "rendah", "panjang", "pendek", "lebar",
    "panas", "dingin", "basah", "kering", "baru", "lama", "tua", "muda",
    "bagus", "jelek", "cantik", "kaya", "miskin", "pintar",
    "senang", "sedih", "marah", "tenang", "cepat", "lambat",
    "dekat", "jauh", "gelap", "terang", "hitam", "putih",
    "dan", "atau", "tapi", "tetapi", "karena", "jika", "kalau",
    "yang", "ini", "itu", "di", "ke", "dari", "untuk", "dengan",
    "pada", "oleh", "akan", "sudah", "belum", "sedang", "telah",
    "tidak", "bukan", "jangan", "sangat", "lebih", "paling", "juga",
    "masih", "lagi", "saja", "semua", "banyak", "sedikit",
    "saya", "aku", "kamu", "dia", "kita", "kami", "mereka",
    "apa", "siapa", "mana", "kapan", "mengapa", "bagaimana", "berapa",
    "ya", "baik", "sama", "lain", "antara", "setelah", "sebelum",
    "umum", "ada", "punya", "jadi", "seperti",
    "hari", "minggu", "bulan", "tahun", "pagi", "siang", "sore", "malam",
}


# Kata daerah yang juga kata Indonesia, nama tempat, nama orang, atau kata Inggris (mis. "bali",
# "padang", "abang"). Tanpa konteks bahasa, kata ini tidak boleh diganti oleh normalize().
_AMBIGUOUS_REGIONAL = frozenset("""
abang abu ada adat adi aji aju akar aki alas alat alek ali alim alon aman amang ambo ambon ameh ami
amis ampera ampun ana anak ang angel anggi angkang angsal ani anom anta antara anyar apik arab arga
ari arit arta arum asa asam asi asma asta asu atma atoh awak awan ayam ayu baba babar babu bade
bagas bagian bagus bahan bajang bajing bakal bakul bal balai balang bali balian balik balok balu
balung banci bandar bang bangka bangkong bangsat bani banjar banyu bapa bapak bara barani barat
bareh bari baring basa basah base basi batang batih batis batok batur bawak bayah bebek becat belah
beling belog bena benang benar benda bendu bengi benter berang beras besi besik beta biang bias bibi
bidang biduak bilik bini biras biru bisa biwir boga bohi boi bojo bokong bola bolong bolongan bondan
bor boru botik buah buda budak budal buin bujang bujur buk bukit bulik bulung bulus bumi bundo
bungah bungo buntu buruan burung buyung cacah cahya cakar cantik cape capek cara carik cau celeng
cemeng cerik cicing cita ciut cokor congo dado dadu dagang daki dalam damel dan dang dara darat dasa
data debata demit den denai dendang di dila dina dini doh doktor dom dongan dor dosa dot doti dua
duda duh duka dulur dung dungo duo duri durus elang eling ema emang emban embe empuk ena enam enda
endah ende endi enem entah erat eta gadang gado gadung gagah gajah galak galang galas gale galeng
gampo ganda ganteng gapang gara garap garing gati gawe gaya gedang geger gelas gelem gelut gemuk
gending geni gerah gering gesang gigi gigir gogo gondang gong goni griya gula gulai guling gulu guru
gusti hade hae haha hajat hal halo harta hata hati hea hela hero hita hite hoda honda horas hotel
hui hulu huta ibing ibu ida ieu iga ihur ikan ikat inang inda indah indit inem ingat ingot intan
ipar isin ito iwak jabu jadi jaga jago jagoan jail jajan jalan jaler jam jambang jambon jampi jamu
jan jangan jangkung jani jaran jari jatuh jawi jejaka jejeh jelema jenang jengah jera jerih jero
jogan jolo jom jua jukung jukut juma kaba kabau kabun kaca kaci kadai kaja kakang kaki kala kalak
kali kalih kalua kaluarga kamen kampid kampung kana kanan kanti kanyang kapak kapal karajo karam
karang karo kasar kata kates kawa kawas kawih kawin kebon keladi kelam kelas kelir kena kenal
kenging kera kereta ketemu kida kiri kita kode kok komal kondur kopal kota krama kuali kuda kudo
kudu kuku kula kuluk kupu kurang kuring kuta kuya labuh lada lading lado lae lain lali lama laman
lambok lambung lamo lampet lampu lan lancah landong lane lantang lao laos lapar lapau lapo lara
larang las latak late latu lau lawah lawang laya layah layang layangan lebak lebet lebihan lega legi
lek lemah lemas lembah lembu lembur lemes lemet lempeng lenga lengis lepen leres liang libur lida
lidah lima limau limo linggih lini lintang liu lobang lobi lode lolong lombok lor lua luang luar
luas luhur luka luncat lunga lungsur lurah maca maesa maha mai main malam malang maleh malih malik
maling maling-maling malu mamak man manari mandar mangga mangkin mangku manis mano mantang mantu
maos mapag mapah mapan mara marga margi martil mas mate mati matua maya med medal medan mega melak
meme menang mendem mendung mener menta mera merah meri mesem mesti metu miak mica milik milu mina
minggah minta mirah mireng misai misan modal mojang molor mora moro motong mua mual mudar muka mula
mulang muni murah muruk muse musti naek nagari naha naik nali nami nanang nande nangis nantang nanti
nari nasida nata natal nek nini nio nipi nipis nunas nusa nyama nyata obat olo ombun on opak ora
orok orta pacah pacahan pacar padang padi paes paga pagi pai pait pakan pala paling paman pameget
pamit pamor panas panca panda pandia pandita panes pang pangeran panto pantun panuah pao para parau
pari pasa pasan pasir pat patang patih patuh patuih patut pawon payah payun peken peluh penari
pengantin pengker pepes pera perak periang perut pesan pesisir pesta petang petani pilar pilih
pinggan pinggir pintu pira pistar pitu poh polo pondok porsi poso prabu prau pring pucuk pulang
pundi pupu pura purba pusat putra putri putu putus rabi rabuk rada raga raja raka raki rakyat rama
rami rampes ran randa rante rap rapat rapot rare raris ras rasa rasian rata ratu raut rebo redi rega
reged reka reman rencang resep resi rikat rimbo ring ripe risak roda roma ron rosa rote rua ruar
rubak rukun rumpun rura sabin sade sae saha sahat saka saking sakit sakti sala salah salaki salam
salin sama samba sambilan samo sampan sampi samping sampun sandal sanes sanga sanjo sapi sapu saput
saro sarung sasak satu saur sawah sawi sayah sayang seda sedeng see segara seger sekar seksi sela
selam selem sema sembe semeng semu semut senang sendok seni sepuh sera serat sere sesa sesah sesak
setra setu sia siap siat sibuk sida sigak siko sila sima simbok simpan sing sipak sira siram sis
siso siti situ siu soca sofa solas solo solu soma sono sore sri sua suara suka suket suko suku sulim
suluh sumur sungkan sungu sungut supa surat surau surup susah suwe swarga tabu tadi tading taen
tagak tahu taka talempong tali talu taluh tamba tambah tambak tanda tangga tani tantang tao tapel
tarang tata tatu taun tawon teba tegal tegang teh teka telaga telu tembang tempo temu tenang tendas
teng tengah teras tetani tian tiang tiba tigan tilelep timbo timpal tina tindak titi titian titip
tobat tombak tong tonga tonggak tongkol tonya topi topong torang truna tua tuah tuan tuang tubu tuju
tukang tulak tulang tumbuh tumit tuna tuni turun tutuk tuwuk uang uap ubi uda udang ujan ulah ulam
ulang ular uli ulos ulu ulun umum una unang unggal uni unte untu upah urang urat urip usah utak
utang wadah wahing wana wani wanita warga warsa warta warung wayah wedang wira wit wos wulan yang
yatra yen
""".split())


def get_slang_dict() -> Dict[str, str]:
    """
    Returns a dictionary of common Indonesian slang words mapped to standard words,
    including words from available regional dictionaries.

    Hasil dibangun ulang setiap pemanggilan (mutable, milik pemanggil).
    Untuk pemakaian berulang gunakan get_slang_dict_cached().
    """
    current_dir = os.path.dirname(__file__)
    # Salin: slang.json bersama di cache, dan kita memodifikasi hasilnya di bawah
    slang_dict = dict(load_dict('slang.json'))
    if not slang_dict:
        print(f"Warning: Slang dictionary not found at {os.path.join(current_dir, 'slang.json')}. Normalization might not work.")
    # Remove problematic slang words before regional dicts load
    if slang_dict.get('teh') == 'kakak perempuan':
        del slang_dict['teh']
    if slang_dict.get('ka') == 'kakak':
        del slang_dict['ka']

    # Build comprehensive Indonesian word set for validation
    indo_words = _build_indonesian_wordset(current_dir)

    # Kamus daerah hanya melengkapi slang.json, tidak pernah menimpanya
    regional_files = [
        'minang_dict.json',
        'bali_dict.json',
        'sunda_dict.json',
        'batak_dict.json',
        'jawa_dict.json',
    ]

    candidates: Dict[str, str] = {}
    conflicting: Set[str] = set()
    for dict_file in regional_files:
        for word, info in load_dict(dict_file).items():
            if not (isinstance(info, dict) and 'arti' in info):
                continue
            key = word.lower()
            # Kata yang juga dikenal dalam bahasa Indonesia atau terlalu pendek tidak diganti
            if (len(key) <= 2 or key in _PROTECTED_INDONESIAN or key in indo_words
                    or key in _AMBIGUOUS_REGIONAL):
                continue
            cleaned = _clean_arti(info['arti'], indo_words)
            if not cleaned:
                continue
            # Arti berbeda antarbahasa (mis. "sia") tidak bisa ditentukan tanpa konteks
            if candidates.setdefault(key, cleaned) != cleaned:
                conflicting.add(key)

    for word, meaning in candidates.items():
        if word not in conflicting:
            slang_dict.setdefault(word, meaning)

    return slang_dict


@lru_cache(maxsize=None)
def get_slang_dict_cached() -> Dict[str, str]:
    """Versi cache dari get_slang_dict. Hasilnya dibagi: jangan dimodifikasi."""
    return get_slang_dict()
