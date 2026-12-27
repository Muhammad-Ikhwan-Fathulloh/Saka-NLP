import saka

def main():
    print("=== Rujukan KBBI ===")
    for word in ("belajar", "tanggung jawab"):
        # Tidak mengakses internet: hanya menyusun tautan ke entri KBBI resmi
        print(f"{word}: {saka.query_kbbi(word)['url']}")

if __name__ == "__main__":
    main()
