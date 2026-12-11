"""Write ``writeup/final/FORM.md``: the texts for the submission form of the write-up.

    ./run python writeup/final/make_form.py

The title is read from ``writeup/tex/main.tex`` and the sizes and SHA-256 from the two files
to upload, so the sheet cannot drift from what is submitted. The user fills in the Zindi
username and the e-mail address on the form; they are not stored here.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FINAL = ROOT / "writeup" / "final"
MAIN = ROOT / "writeup" / "tex" / "main.tex"
SUMMARY = (
    "The write-up asks whether a model trained only on simulated mixtures can estimate the "
    "share of energy that a vessel passage adds to a short window of South African hydrophone "
    "band levels. A small network and boosted trees, trained on the released backgrounds "
    "mixed with passages from VTUAD v1.3.2, recover known additions on held-out stations, "
    "weeks and vessel hulls far better than three simple baselines, with intervals that "
    "respect repeated observations. On real, unaugmented windows the output is low and is "
    "reported as relative acoustic activity, with a site-level map, six cases, controls and "
    "attribution. On the public leaderboard every uploaded model scores below a constant; "
    "the paper reports this gap, what was tested to explain it, the one hypothesis that "
    "remains, and the full order of events around the one change of plan."
)
TEAM = "N/A (individual participant)"
EXTERNAL = (
    "VTUAD (rebuilt) v1.3.2 by Hao Yuan, Wenbo Wang, Tian Li, Guici Chen, Lingjiang Zeng and "
    "Sixian Liu. Source: Zenodo, DOI 10.5281/zenodo.23037895, "
    "https://zenodo.org/records/23037895. Version: 1.3.2. Licence: CC BY 4.0. Derived from "
    "Ocean Networks Canada, Oceans 3.0 (https://doi.org/10.17616/R3RW43). Declared on the "
    "challenge discussion board, thread 37234. No other external data is used."
)
GITHUB = "Not available (the code is in the uploaded archive)"
ONE_LINE = (
    "Simulator-trained models recover added vessel energy on held-out South African stations, "
    "weeks and hulls, yet score below a constant on the leaderboard; the write-up documents "
    "the evidence, the limits and the unexplained gap."
)


def title() -> str:
    found = re.search(r"pdftitle=\{([^}]*)\}", MAIN.read_text(encoding="utf-8"))
    if not found:
        raise SystemExit("main.tex has no pdftitle")
    return found.group(1)


def row(name: str) -> str:
    path = FINAL / name
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return f"| `writeup/final/{name}` | {path.stat().st_size / 1e6:.2f} MB | `{digest}` |"


def main() -> int:
    text = f"""# FORM.md: ข้อความสำหรับฟอร์มส่ง research write-up (H3)

ส่งผ่านฟอร์มที่ลิงก์จากหน้า Info ของการแข่งขัน ก่อน 11:30 UTC ของ 13 ธ.ค. 2026 (18:30 น. ตามเวลาไทย)
หลังจาก reviewer ของ W2 บันทึก PASS และคุณอ่าน PDF แล้ว ฟอร์มรับไฟล์ละไม่เกิน 10 MB

## ไฟล์ที่อัปโหลด

| ไฟล์ | ขนาด | SHA-256 |
|---|---|---|
{row("paper.pdf")}
{row("code.zip")}

ตรวจซ้ำก่อนส่ง: `shasum -a 256 writeup/final/paper.pdf writeup/final/code.zip`
ถ้าไฟล์ถูกสร้างใหม่ ให้รัน `./run python writeup/final/make_form.py` เพื่อให้ตารางนี้ตรงกับไฟล์

## Title

{title()}

## Short summary

{SUMMARY}

## One-sentence summary (ถ้าฟอร์มจำกัดความยาว)

{ONE_LINE}

## ช่องของฟอร์ม (https://tally.so/r/LDK0G2 ลิงก์จากหน้า Info ของการแข่งขัน)

| ช่อง | ค่าที่กรอก |
|---|---|
| Zindi Username | Thiraphop-Chantra |
| Email address | อีเมลของผู้ส่ง (ไม่เก็บในไฟล์นี้) |
| Team name (if applicable) | {TEAM} |
| Title of research write-up | หัวข้อ Title ข้างบน |
| Research abstract / summary | หัวข้อ Short summary ข้างบน |
| Upload your final research write-up (PDF) | `writeup/final/paper.pdf` |
| Did you use external datasets? | Yes |
| If yes, list the datasets, sources, versions and licences | ข้อความ External datasets ข้างล่าง |
| Upload your code or notebook | `writeup/final/code.zip` |
| Link to your GitHub repository (if available) | {GITHUB} |
| Final declaration | ติ๊กทั้ง 4 ข้อ (คำรับรองของผู้ส่ง) |

## External datasets

{EXTERNAL}

## หมายเหตุ

- Code: `code.zip` มี README วิธีรัน, เวอร์ชัน dependency (`uv.lock`, `DEPENDENCIES.txt`),
  วิธีได้ข้อมูลมา และสคริปต์สองตัวที่สร้างทุกอย่างใหม่จากข้อมูลดิบ (`build_data.sh` แล้ว
  `rebuild_cache.sh`) ไม่มีข้อมูลดิบ
- AI assistance: เปิดเผยไว้ในหัวข้อ Reproducibility ของ PDF หนึ่งประโยค ประโยคนั้นเขียนว่า
  ผู้เขียนตรวจโค้ดและบทความทั้งหมดแล้วและรับผิดชอบเอง (ตาม F-30) จึงควรอ่าน PDF และโค้ดก่อนส่ง
"""
    (FINAL / "FORM.md").write_text(text, encoding="utf-8")
    print(f"wrote {(FINAL / 'FORM.md').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
