"""
UAS Grader — Penilaian otomatis chatbot PBA via GitHub + Evomap AI
Rubrik: Fungsionalitas (25%), Integrasi API (20%), Persona (20%),
        Fitur & Kreativitas (15%), Repositori GitHub (10%), Laporan & Presentasi (10%)

Jalankan lokal:
  1. Salin .env.example ke .env lalu isi EVOMAP_API_KEY
  2. python src/grader.py
"""

import os
import re
import csv
import json
import time
import base64
import logging
import datetime
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()  # baca .env otomatis kalau ada

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

EVOMAP_API_KEY = os.environ["EVOMAP_API_KEY"]
EVOMAP_BASE    = "https://api.evomap.ai/v1"
EVOMAP_MODEL   = "evomap-kimi-k2.6"

GITHUB_TOKEN   = os.environ.get("GITHUB_TOKEN", "")
INPUT_CSV      = os.environ.get("INPUT_CSV", "data/submissions.csv")
OUTPUT_DIR     = Path(os.environ.get("OUTPUT_DIR", "output"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

RUBRIK = [
    {"key": "fungsionalitas", "label": "Fungsionalitas chatbot (berjalan tanpa error)", "bobot": 25},
    {"key": "integrasi_api",  "label": "Integrasi API (LLM/AI API terhubung)",          "bobot": 20},
    {"key": "persona",        "label": "Persona & System Prompt (khas, sesuai maharah)", "bobot": 20},
    {"key": "fitur",          "label": "Fitur & Kreativitas (mode, UI terminal, dll.)",  "bobot": 15},
    {"key": "repositori",     "label": "Repositori GitHub (struktur, README, .gitignore)","bobot": 10},
    {"key": "laporan",        "label": "Laporan Singkat & Presentasi Demo",               "bobot": 10},
]

FILES_TO_FETCH = ["chatbot.py", "README.md", ".gitignore", "requirements.txt", ".env.example"]


# ── GitHub helpers ──────────────────────────────────────────────────────────────

def gh_headers():
    h = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return h


def parse_github_url(url):
    url = url.strip().rstrip("/")
    url = re.sub(r"/(tree|blob)/.*$", "", url)
    url = re.sub(r"\.git$", "", url)
    m = re.search(r"github\.com/([^/]+)/([^/]+)", url)
    if m:
        return m.group(1), m.group(2)
    return None


def fetch_repo_tree(owner, repo):
    url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/HEAD?recursive=1"
    r = requests.get(url, headers=gh_headers(), timeout=15)
    if r.status_code != 200:
        log.warning(f"  trees API gagal ({r.status_code}): {owner}/{repo}")
        return []
    return [item["path"] for item in r.json().get("tree", []) if item["type"] == "blob"]


def fetch_file(owner, repo, path):
    url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
    r = requests.get(url, headers=gh_headers(), timeout=15)
    if r.status_code != 200:
        return None
    data = r.json()
    if data.get("encoding") == "base64":
        try:
            return base64.b64decode(data["content"]).decode("utf-8", errors="replace")[:50_000]
        except Exception:
            return None
    return None


def collect_repo_data(url):
    result = {
        "url": url, "is_github": False, "is_streamlit": False,
        "owner": None, "repo": None, "file_list": [], "files": {}, "error": None,
    }

    if "streamlit.app" in url:
        result["is_streamlit"] = True
        result["error"] = "URL adalah Streamlit deployment, bukan repo GitHub"
        return result

    parsed = parse_github_url(url)
    if not parsed:
        result["error"] = "URL bukan GitHub yang valid"
        return result

    owner, repo = parsed
    result["is_github"] = True
    result["owner"] = owner
    result["repo"] = repo

    log.info(f"  Fetching tree: {owner}/{repo}")
    file_list = fetch_repo_tree(owner, repo)
    result["file_list"] = file_list

    if not file_list:
        result["error"] = "Repo tidak dapat diakses atau kosong"
        return result

    for fname in FILES_TO_FETCH:
        match = next((f for f in file_list if f.lower() == fname.lower()), None)
        if match:
            log.info(f"    Fetching {match}")
            result["files"][fname] = fetch_file(owner, repo, match)
            time.sleep(0.3)
        else:
            result["files"][fname] = None

    return result


# ── AI grading ───────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """Kamu adalah asisten dosen Program Studi Pendidikan Bahasa Arab yang bertugas menilai proyek UAS mahasiswa secara objektif dan akurat.

Proyek yang dinilai adalah chatbot pembelajaran bahasa Arab berbasis Python yang menggunakan AI API.

Rubrik penilaian (setiap aspek 0-100):
1. fungsionalitas (bobot 25%): Kode berjalan tanpa error fatal, ada loop percakapan, ada perintah exit/quit, ada greeting pembuka.
2. integrasi_api (bobot 20%): Ada integrasi nyata ke LLM API (Gemini, OpenAI, Groq, Anthropic, OpenRouter, dll.), API key dibaca dari .env, ada error handling untuk API call.
3. persona (bobot 20%): Ada system prompt yang jelas dan khas untuk satu maharah bahasa Arab (Istima', Kalam, Qira'ah, Kitabah, Nahwu/Sharaf, Mufradat), persona konsisten, gaya mengajar pedagogis.
4. fitur (bobot 15%): Ada minimal 3 mode/topik pembelajaran, ada conversation history dalam satu sesi, ada fitur tambahan kreatif.
5. repositori (bobot 10%): Ada file chatbot.py, README.md, requirements.txt, .gitignore, .env.example. README memuat nama, NIM, cara install, fitur.
6. laporan (bobot 10%): README cukup detail sebagai laporan, ada penjelasan alasan pemilihan maharah dan API, ada cara menjalankan.

Berikan skor 0-100 untuk setiap aspek beserta alasan singkat (1-2 kalimat). Jika ada info yang tidak bisa dicek (misal tidak bisa run kode), beri skor berdasarkan bukti kode yang ada.

Jawab HANYA dalam format JSON berikut, tanpa teks lain:
{
  "fungsionalitas": {"skor": 0, "alasan": "..."},
  "integrasi_api":  {"skor": 0, "alasan": "..."},
  "persona":        {"skor": 0, "alasan": "..."},
  "fitur":          {"skor": 0, "alasan": "..."},
  "repositori":     {"skor": 0, "alasan": "..."},
  "laporan":        {"skor": 0, "alasan": "..."},
  "bonus":          {"skor": 0, "alasan": "..."},
  "catatan_umum":   "..."
}

Untuk bonus (0-5): berikan jika ada kreativitas luar biasa, UI terminal yang menarik (rich/colorama), fitur unik, atau hal-hal yang melampaui ketentuan minimum.
"""


def build_prompt(student, repo):
    lines = [
        "## Data mahasiswa",
        f"- Nama  : {student['nama']}",
        f"- NIM   : {student['nim']}",
        f"- Kelas : {student['kelas']}",
        f"- API   : {student['api']}",
        f"- URL   : {student['url']}",
        "",
    ]

    if repo.get("error"):
        lines += ["## Status repo", f"ERROR: {repo['error']}", ""]
    else:
        lines += [
            f"## Struktur repo ({repo['owner']}/{repo['repo']})",
            f"File yang ditemukan: {', '.join(repo['file_list'][:50]) or '(kosong)'}",
            "",
            "File wajib yang berhasil diambil:",
        ]
        for fname in FILES_TO_FETCH:
            found = repo["files"].get(fname)
            lines.append(f"  - {fname}: {'ADA' if found else 'TIDAK ADA'}")
        lines.append("")

        for fname in FILES_TO_FETCH:
            content = repo["files"].get(fname)
            if content:
                lines += [f"## Isi {fname}", "```", content[:8000], "```", ""]

    if repo.get("is_streamlit"):
        lines += ["## Catatan", "Mahasiswa submit Streamlit deployment URL, bukan repo GitHub langsung.", ""]

    return "\n".join(lines)


def grade_with_ai(student, repo):
    prompt = build_prompt(student, repo)
    payload = {
        "model": EVOMAP_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": prompt},
        ],
        "max_tokens": 1000,
        "temperature": 0,
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer sk-evomap-{EVOMAP_API_KEY}",
    }

    raw = ""
    try:
        r = requests.post(f"{EVOMAP_BASE}/chat/completions", headers=headers, json=payload, timeout=60)
        r.raise_for_status()
        raw = r.json()["choices"][0]["message"]["content"].strip()
        raw = re.sub(r"^```json\s*", "", raw)
        raw = re.sub(r"```\s*$", "", raw)
        return json.loads(raw)

    except json.JSONDecodeError as e:
        log.error(f"  JSON parse error: {e}\n  Raw: {raw[:200]}")
        return {"error": f"JSON parse error: {e}"}
    except requests.HTTPError as e:
        log.error(f"  HTTP error: {e} — {r.text[:200]}")
        return {"error": f"HTTP {r.status_code}: {r.text[:100]}"}
    except Exception as e:
        log.error(f"  API error: {e}")
        return {"error": str(e)}


# ── Kalkulasi ────────────────────────────────────────────────────────────────────

def calc_nilai_akhir(ai_result):
    if "error" in ai_result:
        return 0.0
    total = 0.0
    for r in RUBRIK:
        skor = ai_result.get(r["key"], {}).get("skor", 0)
        total += skor * (r["bobot"] / 100)
    bonus = ai_result.get("bonus", {}).get("skor", 0)
    return round(min(100.0, total + bonus), 1)


def grade_label(nilai):
    if nilai >= 90: return "A"
    if nilai >= 80: return "B+"
    if nilai >= 70: return "B"
    if nilai >= 60: return "C"
    if nilai >= 50: return "D"
    return "E"


# ── CSV I/O ──────────────────────────────────────────────────────────────────────

def load_submissions(path):
    students = []
    seen_nim = set()

    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            kelas = row.get("KELAS", "").strip()
            cols  = list(row.values())

            if kelas == "Kelas D":
                nama = row.get("Nama Lengkap", "").strip() or (cols[3].strip() if len(cols) > 3 else "")
                nim  = row.get("NIM", "").strip()           or (cols[4].strip() if len(cols) > 4 else "")
            else:
                nama = cols[5].strip() if len(cols) > 5 else ""
                nim  = cols[6].strip() if len(cols) > 6 else ""

            url = row.get("Link Proyek Github", "").strip()
            api = row.get("Layanan API", "").strip()

            if not nim or not url:
                continue
            if nim in seen_nim:
                log.info(f"Skip duplikat NIM {nim} ({nama})")
                continue
            seen_nim.add(nim)
            students.append({"nama": nama, "nim": nim, "kelas": kelas, "url": url, "api": api})

    log.info(f"Total mahasiswa unik: {len(students)}")
    return students


def save_results(results):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    # CSV
    csv_path = OUTPUT_DIR / f"nilai_uas_{ts}.csv"
    fieldnames = (
        ["nim", "nama", "kelas", "url", "api", "nilai_akhir", "grade"]
        + [r["key"] for r in RUBRIK]
        + ["bonus"]
        + [f"alasan_{r['key']}" for r in RUBRIK]
        + ["alasan_bonus", "catatan_umum", "error"]
    )
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)
    log.info(f"CSV tersimpan: {csv_path}")

    # Markdown
    md_path = OUTPUT_DIR / f"laporan_uas_{ts}.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(f"# Laporan Penilaian UAS — Chatbot PBA\n\n")
        f.write(f"Dibuat: {datetime.datetime.now().strftime('%d %B %Y %H:%M')}\n\n")
        f.write(f"Total mahasiswa dinilai: **{len(results)}**\n\n")

        nilai_list = [r["nilai_akhir"] for r in results if isinstance(r["nilai_akhir"], (int, float))]
        if nilai_list:
            f.write(f"Rata-rata: **{sum(nilai_list)/len(nilai_list):.1f}** | ")
            f.write(f"Tertinggi: **{max(nilai_list)}** | Terendah: **{min(nilai_list)}**\n\n")

        f.write("---\n\n")
        for r in sorted(results, key=lambda x: x.get("nilai_akhir", 0), reverse=True):
            f.write(f"## {r['nama']} — {r['nim']} ({r['kelas']})\n\n")
            f.write(f"**Nilai akhir: {r['nilai_akhir']} ({r['grade']})**\n\n")
            f.write(f"API: {r['api']}  \nRepo: {r['url']}\n\n")
            if r.get("error"):
                f.write(f"> Error: {r['error']}\n\n")
            else:
                f.write("| Aspek | Bobot | Skor | Alasan |\n|-------|-------|------|--------|\n")
                for rubrik in RUBRIK:
                    k = rubrik["key"]
                    f.write(f"| {rubrik['label'].split('(')[0].strip()} | {rubrik['bobot']}% | {r.get(k, '-')} | {r.get(f'alasan_{k}', '')} |\n")
                f.write(f"| Bonus | — | +{r.get('bonus', 0)} | {r.get('alasan_bonus', '')} |\n")
                if r.get("catatan_umum"):
                    f.write(f"\n**Catatan:** {r['catatan_umum']}\n")
            f.write("\n---\n\n")

    log.info(f"Laporan tersimpan: {md_path}")
    return csv_path, md_path


# ── Main ─────────────────────────────────────────────────────────────────────────

def main():
    log.info("=== UAS Grader mulai ===")
    students = load_submissions(INPUT_CSV)
    results  = []

    for i, student in enumerate(students, 1):
        log.info(f"[{i}/{len(students)}] {student['nama']} ({student['nim']})")

        repo = collect_repo_data(student["url"])
        log.info("  Menilai dengan AI...")
        ai = grade_with_ai(student, repo)

        row = {
            "nim":          student["nim"],
            "nama":         student["nama"],
            "kelas":        student["kelas"],
            "url":          student["url"],
            "api":          student["api"],
            "nilai_akhir":  calc_nilai_akhir(ai),
            "grade":        grade_label(calc_nilai_akhir(ai)),
            "error":        ai.get("error", ""),
            "catatan_umum": ai.get("catatan_umum", ""),
        }
        for r in RUBRIK:
            k = r["key"]
            row[k]             = ai.get(k, {}).get("skor", "") if isinstance(ai.get(k), dict) else ""
            row[f"alasan_{k}"] = ai.get(k, {}).get("alasan", "") if isinstance(ai.get(k), dict) else ""

        bonus_data       = ai.get("bonus", {})
        row["bonus"]          = bonus_data.get("skor", 0) if isinstance(bonus_data, dict) else 0
        row["alasan_bonus"]   = bonus_data.get("alasan", "") if isinstance(bonus_data, dict) else ""

        results.append(row)
        log.info(f"  Nilai akhir: {row['nilai_akhir']} ({row['grade']})")
        time.sleep(1)

    save_results(results)
    log.info("=== Selesai ===")


if __name__ == "__main__":
    main()
