# UAS Auto Grader — Chatbot PBA

Tool penilaian otomatis proyek UAS mahasiswa Program Studi Pendidikan Bahasa Arab.  
Menggunakan **Evomap AI** (model `evomap-kimi-k2.6`) untuk menganalisis kode dan repo GitHub mahasiswa, lalu menghasilkan nilai sesuai rubrik UAS.

---

## Cara kerja

```
CSV Google Form → prepare_csv.py → data/submissions.csv
                                          ↓
                               GitHub API: fetch repo tree
                               GitHub API: fetch chatbot.py, README.md, dll.
                                          ↓
                               Evomap AI: analisis & nilai tiap aspek rubrik
                                          ↓
                          output/nilai_uas_YYYYMMDD.csv
                          output/laporan_uas_YYYYMMDD.md
```

---

## Setup

### 1. Clone repo & install dependencies

```bash
git clone https://github.com/<username>/uas-grader-pba.git
cd uas-grader-pba
pip install -r requirements.txt
```

### 2. Buat file .env

```bash
cp .env.example .env
# Buka .env, isi EVOMAP_API_KEY dengan API key lu
```

### 3. Siapkan data submissions

```bash
# Taruh CSV Google Form mentah di:
cp /path/to/download.csv data/raw_form.csv

# Bersihkan (deduplikasi, hapus API key mahasiswa yang bocor, dll.)
python src/prepare_csv.py
```

> **Penting:** Jangan commit `data/raw_form.csv` — file itu mengandung API key mahasiswa.  
> File `.gitignore` sudah mengecualikannya.

---

## Menjalankan

```bash
python src/grader.py
```

Script akan memproses semua mahasiswa satu per satu, log progres ke terminal, dan menyimpan hasil ke folder `output/`.

---

## Output

| File | Keterangan |
|------|------------|
| `output/nilai_uas_YYYYMMDD_HHMMSS.csv` | Rekap nilai semua mahasiswa, siap dibuka di Excel |
| `output/laporan_uas_YYYYMMDD_HHMMSS.md` | Laporan lengkap dengan alasan penilaian per aspek |

### Kolom CSV output

| Kolom | Keterangan |
|-------|------------|
| `nim`, `nama`, `kelas` | Identitas mahasiswa |
| `nilai_akhir` | Nilai 0–100 |
| `grade` | A / B+ / B / C / D / E |
| `fungsionalitas` … `laporan` | Skor 0–100 per aspek rubrik |
| `alasan_*` | Alasan AI per aspek |
| `bonus` | Poin bonus kreativitas (0–5) |
| `catatan_umum` | Catatan umum AI |

---

## Rubrik penilaian

| # | Aspek | Bobot |
|---|-------|-------|
| 1 | Fungsionalitas chatbot (berjalan tanpa error) | 25% |
| 2 | Integrasi API (LLM/AI API terhubung) | 20% |
| 3 | Persona & System Prompt (khas, sesuai maharah) | 20% |
| 4 | Fitur & Kreativitas (mode, UI terminal, dll.) | 15% |
| 5 | Repositori GitHub (struktur, README, .gitignore) | 10% |
| 6 | Laporan Singkat & Presentasi Demo | 10% |
| + | Bonus kreativitas | +0–5 |

---

## Struktur proyek

```
uas-grader/
├── src/
│   ├── grader.py          # Script utama penilaian
│   └── prepare_csv.py     # Bersihkan CSV Google Form
├── data/
│   └── submissions.csv    # CSV bersih (di-commit)
├── output/                # Hasil nilai (di-commit)
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Catatan

- **Repo Streamlit** (tanpa GitHub) mendapat penilaian terbatas karena kode tidak bisa diambil.
- **Repo bersama** beberapa mahasiswa perlu verifikasi manual — AI akan memberi nilai sama untuk semua yang pakai repo yang sama.
- Nilai AI bersifat *draft* — dosen tetap bisa mengedit CSV sebelum difinalisasi.
