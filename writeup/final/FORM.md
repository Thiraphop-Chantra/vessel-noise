# FORM.md: ข้อความสำหรับฟอร์มส่ง research write-up (H3)

ส่งผ่านฟอร์มที่ลิงก์จากหน้า Info ของการแข่งขัน ก่อน 11:30 UTC ของ 13 ธ.ค. 2026 (18:30 น. ตามเวลาไทย)
หลังจาก reviewer ของ W2 บันทึก PASS และคุณอ่าน PDF แล้ว ฟอร์มรับไฟล์ละไม่เกิน 10 MB

## ไฟล์ที่อัปโหลด

| ไฟล์ | ขนาด | SHA-256 |
|---|---|---|
| `writeup/final/paper.pdf` | 0.24 MB | `d6b8b0c9f655caf84d714bbc1fef6fc3f1b223f57c4044bf844fc27ba8702f47` |
| `writeup/final/code.zip` | 4.74 MB | `28cf1f4166f29742dde4e21515d670aa97daa0bf9fafd358d4c5ab07a56e8ff2` |

ตรวจซ้ำก่อนส่ง: `shasum -a 256 writeup/final/paper.pdf writeup/final/code.zip`
ถ้าไฟล์ถูกสร้างใหม่ ให้รัน `./run python writeup/final/make_form.py` เพื่อให้ตารางนี้ตรงกับไฟล์

## Title

Added vessel energy in South African hydrophone data: held-out evidence and an unexplained leaderboard gap

## Short summary

The write-up asks whether a model trained only on simulated mixtures can estimate the share of energy that a vessel passage adds to a short window of South African hydrophone band levels. A small network and boosted trees, trained on the released backgrounds mixed with passages from VTUAD v1.3.2, recover known additions on held-out stations, weeks and vessel hulls far better than three simple baselines, with intervals that respect repeated observations. On real, unaugmented windows the output is low and is reported as relative acoustic activity, with a site-level map, six cases, controls and attribution. On the public leaderboard every uploaded model scores below a constant; the paper reports this gap, what was tested to explain it, the one hypothesis that remains, and the full order of events around the one change of plan.

## One-sentence summary (ถ้าฟอร์มจำกัดความยาว)

Simulator-trained models recover added vessel energy on held-out South African stations, weeks and hulls, yet score below a constant on the leaderboard; the write-up documents the evidence, the limits and the unexplained gap.

## ช่องที่คุณกรอกเอง

- Zindi username: (กรอกในฟอร์ม; บน PDF พิมพ์ไว้ว่า Thiraphop-Chantra)
- อีเมล: (กรอกในฟอร์ม)

## สิ่งที่ฟอร์มอาจถาม

- External data: VTUAD (rebuilt) v1.3.2, DOI 10.5281/zenodo.23037895, CC BY 4.0
  (ประกาศไว้ในกระทู้ 37234 แล้ว)
- Code: `code.zip` มี README วิธีรัน, เวอร์ชัน dependency (`uv.lock`, `DEPENDENCIES.txt`)
  และวิธีได้ข้อมูลมา ไม่มีข้อมูลดิบ
- AI assistance: เปิดเผยไว้ในหัวข้อ Reproducibility ของ PDF หนึ่งประโยค ประโยคนั้นเขียนว่า
  ผู้เขียนตรวจโค้ดและบทความทั้งหมดแล้วและรับผิดชอบเอง (ตาม F-30) จึงควรอ่าน PDF และโค้ดก่อนส่ง
