"""
prepare_csv.py — Bersihkan CSV Google Form UAS PBA
Jalankan sekali sebelum push: python src/prepare_csv.py

Input : data/raw_form.csv   (CSV mentah dari Google Form)
Output: data/submissions.csv (CSV bersih, API key dihapus)
"""

import csv
import re
import sys
from pathlib import Path

RAW_CSV = Path("data/raw_form.csv")
OUT_CSV = Path("data/submissions.csv")
OUT_CSV.parent.mkdir(parents=True, exist_ok=True)


def clean_url(url: str) -> str:
    url = url.strip()
    # hapus sub-path /tree/main, /blob/main/xxx agar hanya sisa owner/repo
    url = re.sub(r"/(tree|blob)/.*$", "", url)
    url = re.sub(r"\.git\s*$", "", url)
    # hapus trailing whitespace/newlines
    url = url.split("\n")[0].strip()
    return url


def is_github_url(url: str) -> bool:
    return "github.com" in url.lower()


def is_streamlit_url(url: str) -> bool:
    return "streamlit.app" in url.lower()


def parse_row(row: dict, cols: list) -> dict | None:
    kelas = row.get("KELAS", "").strip()

    if kelas == "Kelas D":
        nama = (row.get("Nama Lengkap") or (cols[3] if len(cols) > 3 else "")).strip()
        nim  = (row.get("NIM")          or (cols[4] if len(cols) > 4 else "")).strip()
    else:
        nama = (cols[5] if len(cols) > 5 else "").strip()
        nim  = (cols[6] if len(cols) > 6 else "").strip()

    url = clean_url(row.get("Link Proyek Github", ""))
    api = row.get("Layanan API", "").strip()
    # Bersihkan nama API — buang teks panjang seperti URL
    api = api.split("(")[0].split("http")[0].strip()[:50]

    if not nim or not url:
        return None

    # Deteksi URL tidak valid
    url_type = "github" if is_github_url(url) else ("streamlit" if is_streamlit_url(url) else "unknown")

    return {
        "nama":     nama,
        "nim":      nim,
        "kelas":    kelas,
        "url":      url,
        "api":      api,
        "url_type": url_type,
        # API key SENGAJA tidak disertakan — sudah dihapus demi keamanan
    }


def main():
    if not RAW_CSV.exists():
        print(f"File tidak ditemukan: {RAW_CSV}")
        print("Taruh CSV Google Form di data/raw_form.csv")
        sys.exit(1)

    students = []
    seen_nim = {}

    with open(RAW_CSV, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, 2):
            cols = list(row.values())
            parsed = parse_row(row, cols)
            if not parsed:
                print(f"  Baris {i}: skip (NIM/URL kosong)")
                continue

            nim = parsed["nim"]
            if nim in seen_nim:
                print(f"  Baris {i}: duplikat NIM {nim} ({parsed['nama']}) — skip")
                continue
            seen_nim[nim] = parsed["nama"]

            if parsed["url_type"] == "unknown":
                print(f"  Baris {i}: URL tidak dikenal untuk {parsed['nama']} — tetap dimasukkan")

            students.append(parsed)

    fieldnames = ["nim", "nama", "kelas", "url", "api", "url_type"]
    with open(OUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(students)

    print(f"\nSelesai: {len(students)} mahasiswa → {OUT_CSV}")
    gh  = sum(1 for s in students if s["url_type"] == "github")
    st  = sum(1 for s in students if s["url_type"] == "streamlit")
    unk = sum(1 for s in students if s["url_type"] == "unknown")
    print(f"  GitHub   : {gh}")
    print(f"  Streamlit: {st}  (akan dinilai terbatas — tidak ada kode)")
    print(f"  Lainnya  : {unk}")


if __name__ == "__main__":
    main()
