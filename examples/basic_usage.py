"""
Basic Usage Example for Saka-NLP
This file demonstrates how to use the core features of the Saka-NLP framework synchronously.
"""

import saka

def main():
    print("=== 1. Tokenization ===")
    text = "Belajar NLP sambil rebahan di era konektivitas 5G."
    tokens = saka.tokenize(text)
    print("Teks Asli:", text)
    print("Tokens:", tokens)
    print()

    print("=== 2. Normalization (Slang) ===")
    slang_text = "gw lg ngapain ya klo kyk gini"
    normalized = saka.normalize(slang_text)
    print("Slang:", slang_text)
    print("Baku:", normalized)
    print()

    print("=== 3. Morphological Analysis ===")
    word = "mempertanggungjawabkan"
    analysis = saka.analyze(word)
    print("Kata:", word)
    print("Root (Kata Dasar):", analysis["root"])
    print("Prefiks (Awalan):", analysis["prefixes"])
    print("Sufiks (Akhiran):", analysis["suffixes"])
    print()

    print("=== 4. Rujukan KBBI ===")
    print("Entri KBBI resmi:", saka.query_kbbi("belajar")["url"])
    print()

    print("=== 5. Stopwords ===")
    stopwords = saka.get_stopwords()
    print("Jumlah Stopwords dalam dataset:", len(stopwords))
    sample_words = ["yang", "di", "nlp", "teknologi", "karena"]
    for w in sample_words:
        print(f"Apakah '{w}' termasuk stopword? {'Ya' if w in stopwords else 'Tidak'}")


if __name__ == "__main__":
    main()
